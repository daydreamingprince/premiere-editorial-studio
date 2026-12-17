from __future__ import annotations

import gzip
import hashlib
import os
import re
import shutil
import tempfile
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Iterable
from xml.sax.saxutils import escape as xml_escape, unescape as xml_unescape

from . import __version__
from .errors import ValidationError
from .qc import inspect_export, render_qc_markdown
from .util import atomic_write_json, atomic_write_text, sha256_file, slugify, utc_now
from .workspace import Workspace


def _require_file(path: Path | str, label: str) -> Path:
    candidate = Path(path).expanduser()
    if not candidate.is_file():
        raise ValidationError(f"{label} not found: {candidate}")
    return candidate.resolve()


def _rewrite_project(project_bytes: bytes, project_path: Path, mappings: list[dict[str, str]]) -> tuple[bytes, dict[str, int]]:
    was_gzip = project_bytes[:2] == b"\x1f\x8b"
    try:
        raw = gzip.decompress(project_bytes) if was_gzip else project_bytes
        text = raw.decode("utf-8-sig" if raw.startswith(b"\xef\xbb\xbf") else "utf-8")
        ET.fromstring(text.encode("utf-8"))
    except Exception as exc:
        raise ValidationError(f"Project file is not a valid gzip/XML Premiere project: {exc}") from exc
    project_dir = project_path.parent.resolve()
    abs_count = 0; rel_count = 0
    for mapping in mappings:
        original = Path(mapping["original"]); new_abs = mapping["new_abs"]; new_rel = mapping["new_rel"]
        found_abs = False
        variants = {str(original), str(original.resolve())}
        for old in sorted(variants, key=len, reverse=True):
            for old_form, new_form in [(old, new_abs), (xml_escape(old), xml_escape(new_abs))]:
                if old_form and old_form in text:
                    count = text.count(old_form); text = text.replace(old_form, new_form); abs_count += count; found_abs = True
        if not found_abs:
            raise ValidationError(f"Project does not contain the expected absolute media reference for '{original.name}'. Refusing to claim it was relinked.")
        original_parts = tuple(part for part in original.resolve().parts if part not in {"/", "\\"})
        rel_pattern = re.compile(r"(<RelativePath>)([^<]*)(</RelativePath>)")
        def _replace_rel(match: re.Match[str]) -> str:
            nonlocal rel_count
            raw_value = xml_unescape(match.group(2)).replace("\\", "/").strip()
            parts = tuple(part for part in raw_value.split("/") if part not in {"", ".", ".."})
            if len(parts) >= 2 and len(parts) <= len(original_parts) and original_parts[-len(parts):] == parts:
                rel_count += 1; return match.group(1) + xml_escape(new_rel) + match.group(3)
            return match.group(0)
        text = rel_pattern.sub(_replace_rel, text)
    for mapping in mappings:
        original_abs = mapping["original"]
        if original_abs in text or xml_escape(original_abs) in text:
            raise ValidationError("Project relink left an original media path behind; refusing to package an unverified project.")
    try:
        ET.fromstring(text.encode("utf-8"))
    except Exception as exc:
        raise ValidationError(f"Relinked project XML failed validation: {exc}") from exc
    result = text.encode("utf-8")
    if was_gzip:
        result = gzip.compress(result, mtime=0)
    return result, {"absolute_replacements": abs_count, "relative_replacements": rel_count}


def package_delivery(ws: Workspace, project: str, *, export_path: Path | str, project_file: Path | str, media_files: Iterable[Path | str] = (), caption_files: Iterable[Path | str] = (), expected_width: int | None = None, expected_height: int | None = None, expected_fps: float | None = None, expected_duration_s: float | None = None, duration_tolerance_s: float = 0.12, target_lufs: float | None = None, tolerance_lu: float = 2.0, max_true_peak_dbfs: float = -1.0) -> dict[str, Any]:
    export = _require_file(export_path, "Export video")
    original_project = _require_file(project_file, "Premiere project")
    media: list[Path] = []
    for item in media_files:
        candidate = _require_file(item, "Referenced media")
        if candidate not in media:
            media.append(candidate)
    captions: list[Path] = []
    for item in caption_files:
        candidate = _require_file(item, "Caption file")
        if candidate.name in {c.name for c in captions}:
            raise ValidationError(f"Duplicate caption filename would collide in the bundle: {candidate.name}")
        captions.append(candidate)
    qc_report = inspect_export(export, expected_width=expected_width, expected_height=expected_height, expected_fps=expected_fps, expected_duration_s=expected_duration_s, duration_tolerance_s=duration_tolerance_s, target_lufs=target_lufs, tolerance_lu=tolerance_lu, max_true_peak_dbfs=max_true_peak_dbfs)
    if not qc_report["passed"]:
        summary = "; ".join(f"{b['id']}: {b['detail']}" for b in qc_report["blockers"])
        raise ValidationError(f"Export QC failed, so nothing was packaged: {summary}")
    project_bytes = original_project.read_bytes()
    original_project_sha = hashlib.sha256(project_bytes).hexdigest()
    state = ws.ensure_state(project); final_root = ws.finished_dir(project); slug = slugify(project, "project")
    archive_root = state / "archive"; archive_root.mkdir(parents=True, exist_ok=True)
    existing_archives = sorted(p for p in archive_root.glob("finished-*") if p.is_dir())
    release = len(existing_archives) + 1 + (1 if final_root.exists() else 0)
    staging = Path(tempfile.mkdtemp(prefix=".delivery-", dir=state))
    archived: Path | None = None
    try:
        # Video
        extension = export.suffix.lower() or ".mp4"
        video_rel = f"video/{slug}_master{extension}"; video_dest = staging / video_rel; video_dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(export, video_dest)
        # Media collection with collision-safe names
        media_entries: list[dict[str, Any]] = []; mappings: list[dict[str, str]] = []; used_names: set[str] = set(); media_root = staging / "premiere" / "media"; media_root.mkdir(parents=True, exist_ok=True)
        for source in media:
            digest = sha256_file(source); name = source.name; stem, suffix = source.stem, source.suffix
            if name.lower() in used_names:
                name = f"{stem}-{digest[:8]}{suffix}"; name = name.lower() if name.lower() not in used_names else f"{stem}-{digest[:8]}-{uuid.uuid4().hex[:4]}{suffix}"
            used_names.add(name.lower()); bundled_rel = f"premiere/media/{name}"; target = media_root / name; shutil.copyfile(source, target)
            if sha256_file(target) != digest:
                raise ValidationError(f"Copied media failed integrity check: {source.name}")
            final_abs = str((final_root / bundled_rel).resolve(strict=False))
            mappings.append({"original": str(source), "new_abs": final_abs, "new_rel": f"media/{name}"})
            media_entries.append({"original": str(source), "bundled": bundled_rel, "sha256": digest, "bytes": target.stat().st_size})
        # Relink project into the final bundle location (absolute + portable relative links)
        rewritten, relink_stats = _rewrite_project(project_bytes, original_project, mappings)
        project_rel = f"premiere/{slug}.prproj"; project_dest = staging / project_rel; project_dest.parent.mkdir(parents=True, exist_ok=True); project_dest.write_bytes(rewritten)
        # Captions
        caption_entries: dict[str, dict[str, Any]] = {}
        if captions:
            cap_root = staging / "captions"; cap_root.mkdir(parents=True, exist_ok=True)
            for caption in captions:
                dest = cap_root / caption.name; shutil.copyfile(caption, dest)
                caption_entries[caption.name] = {"bundled": f"captions/{caption.name}", "sha256": sha256_file(dest), "bytes": dest.stat().st_size}
        # QC report + manifest
        qc_markdown = render_qc_markdown(qc_report, project=project); atomic_write_text(staging / "QC-REPORT.md", qc_markdown)
        manifest: dict[str, Any] = {
            "schema_version": 1, "project": project, "title": project, "release": release, "generated_at": utc_now(),
            "status": "technically_verified_awaiting_human_review",
            "files": {"video": video_rel, "premiere_project": project_rel, "media": media_entries, "captions": caption_entries, "qc_report": "QC-REPORT.md"},
            "original_project_sha256": original_project_sha, "packaged_project_sha256": sha256_file(project_dest), "relink": relink_stats,
            "qc": qc_report,
            "review": {"human_review_status": "awaiting_human_review", "human_listening_performed": False, "note": "Automated technical QC passed; a person must watch/listen and approve the creative result before publication."},
            "software": {"name": "Premiere Editorial Studio", "version": __version__},
            "notes": ["All media referenced by the bundle project is collected under premiere/media/. Absolute links target the final finished folder; relative links stay valid if the finished folder is moved.", "Raw inputs in unedited/ were not modified."],
        }
        atomic_write_json(staging / "delivery-manifest.json", manifest)
        # Publish: archive old finished release, then atomic rename of fully built staging directory
        final_root.parent.mkdir(parents=True, exist_ok=True)
        if final_root.exists():
            archived = archive_root / f"finished-{utc_now().replace(':', '').replace('-', '').replace('T', '-')}-{uuid.uuid4().hex[:6]}"
            os.replace(final_root, archived)
        try:
            os.replace(staging, final_root)
        except Exception:
            if archived is not None and not final_root.exists():
                os.replace(archived, final_root); archived = None
            raise
        manifest["archive_previous"] = str(archived) if archived is not None else None
        return manifest
    except OSError as exc:
        raise ValidationError(f"Delivery packaging failed: {exc}") from exc
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
