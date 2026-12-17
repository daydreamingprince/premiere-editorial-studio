from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .errors import ValidationError
from .media import probe_media
from .util import atomic_write_json, sha256_file, utc_now
from .workspace import Workspace

VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".mts", ".mxf", ".mpg", ".mpeg"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".aiff", ".aif", ".ogg", ".opus", ".wma"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".heic", ".svg", ".bmp"}
DOC_EXTS = {".md", ".txt", ".srt", ".vtt", ".json", ".pdf", ".docx", ".rtf", ".fdx", ".csv", ".yaml", ".yml"}
REFERENCE_DIRS = {"reference", "references", "inspo", "inspiration"}


def _underlying_kind(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in VIDEO_EXTS:
        return "video"
    if ext in AUDIO_EXTS:
        return "audio"
    if ext in IMAGE_EXTS:
        return "image"
    if ext in DOC_EXTS:
        return "doc"
    return "other"


def _classify(rel: Path) -> tuple[str, str, str]:
    underlying = _underlying_kind(rel)
    parts = rel.parts
    if any(part.lower() in REFERENCE_DIRS for part in parts[:-1]):
        return "reference", underlying, "reference"
    role = parts[0].lower() if len(parts) > 1 else "root"
    return underlying, underlying, role


def _update_run(ws: Workspace, project: str, status: str) -> None:
    state = ws.state_dir(project)
    run_path = state / "run.json"
    now = utc_now()
    run: dict[str, Any] = {}
    if run_path.is_file():
        try:
            run = json.loads(run_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            run = {}
    run.setdefault("schema_version", 1)
    run.setdefault("project", project)
    run.setdefault("created_at", now)
    run.update(updated_at=now, status=status)
    atomic_write_json(run_path, run)


def inspect_project(ws: Workspace, project: str) -> dict[str, Any]:
    source = ws.source_dir(project)
    if not source.is_dir():
        raise ValidationError(f"Input folder 'unedited/{project}/' does not exist. Create it and add your footage first.")
    state = ws.ensure_state(project)
    assets: list[dict[str, Any]] = []
    by_hash: dict[str, dict[str, Any]] = {}
    skipped_symlinks: list[str] = []
    for dirpath, dirnames, filenames in os.walk(source, followlinks=False):
        dirnames.sort()
        current = Path(dirpath)
        kept_dirs = []
        for dirname in dirnames:
            full = current / dirname
            if full.is_symlink():
                skipped_symlinks.append(full.relative_to(source).as_posix())
            else:
                kept_dirs.append(dirname)
        dirnames[:] = kept_dirs
        for filename in sorted(filenames):
            if filename == ".DS_Store":
                continue
            full = current / filename
            rel = full.relative_to(source)
            if full.is_symlink() or not full.is_file():
                skipped_symlinks.append(rel.as_posix())
                continue
            digest = sha256_file(full)
            if digest in by_hash:
                by_hash[digest]["aliases"].append(rel.as_posix())
                continue
            kind, media_kind, role = _classify(rel)
            asset: dict[str, Any] = {
                "asset_id": f"asset_{digest[:12]}",
                "path": rel.as_posix(),
                "aliases": [],
                "sha256": digest,
                "bytes": full.stat().st_size,
                "kind": kind,
                "media_kind": media_kind,
                "role": role,
                "rights": "user_supplied_unknown_license",
                "generated": False,
            }
            if kind == "video" or (kind == "reference" and media_kind == "video"):
                try:
                    asset["probe"] = probe_media(full)
                except ValidationError as exc:
                    asset["probe_error"] = str(exc)
            elif kind == "audio" or (kind == "reference" and media_kind == "audio"):
                try:
                    asset["probe"] = probe_media(full)
                except ValidationError as exc:
                    asset["probe_error"] = str(exc)
            elif media_kind == "doc":
                asset["text_preview"] = full.read_text(encoding="utf-8", errors="replace")[:4000] if full.suffix.lower() in {".md", ".txt", ".srt", ".vtt", ".json", ".csv", ".yaml", ".yml"} else ""
            assets.append(asset)
            by_hash[digest] = asset
    assets.sort(key=lambda a: a["path"])
    result: dict[str, Any] = {
        "schema_version": 1,
        "project": project,
        "generated_at": utc_now(),
        "source_dir": source.relative_to(ws.root).as_posix(),
        "assets": assets,
        "counts": {"unique_assets": len(assets), "total_files": len(assets) + sum(len(a["aliases"]) for a in assets), "skipped_symlinks": len(skipped_symlinks)},
        "skipped_symlinks": skipped_symlinks,
        "notes": ["Source files are read-only. Rights remain unknown until confirmed."],
    }
    atomic_write_json(state / "inventory.json", result)
    _update_run(ws, project, "inspected")
    return result
