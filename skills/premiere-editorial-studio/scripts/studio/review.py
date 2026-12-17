from __future__ import annotations

import copy
import fcntl
import json
import math
import os
import re
import shutil
import tempfile
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .errors import ValidationError
from .util import atomic_write_json, utc_now
from .workspace import Workspace

MAX_BODY_CHARS = 4000
MAX_NOTE_CHARS = 2000
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
VERSION_DIR_RE = re.compile(r"^v([0-9]{3,})$")
EFFECT_KINDS = {"title", "caption", "sound", "sfx", "music", "grade", "transition", "overlay", "vfx", "3d", "other"}
AUTHORS = {"user", "editor"}
STATUSES = {"open", "resolved", "wontfix"}
ANCHOR_KINDS = {"moment", "cut", "effect", "general"}
EPSILON = 1e-6

_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()


def _thread_lock(key: str) -> threading.RLock:
    with _LOCKS_GUARD:
        lock = _LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _LOCKS[key] = lock
        return lock


def _number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValidationError(f"{name} must be a finite number.")
    return float(value)


def _integer(value: Any, name: str, minimum: int = 1) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValidationError(f"{name} must be an integer >= {minimum}.")
    return value


def _identifier(value: Any, name: str) -> str:
    if not isinstance(value, str) or not ID_RE.fullmatch(value):
        raise ValidationError(f"{name} must be a safe identifier (letters, digits, underscore, hyphen, dot).")
    return value


def _validate_body(body: Any, *, field: str = "Comment body", max_chars: int = MAX_BODY_CHARS) -> str:
    if not isinstance(body, str):
        raise ValidationError(f"{field} must be text.")
    cleaned = body.strip()
    if not cleaned:
        raise ValidationError(f"{field} cannot be empty.")
    if len(cleaned) > max_chars:
        raise ValidationError(f"{field} exceeds {max_chars} characters.")
    if any(0xD800 <= ord(ch) <= 0xDFFF for ch in cleaned):
        raise ValidationError(f"{field} contains invalid Unicode surrogate code points.")
    return cleaned


def validate_manifest(raw: Any, project: str) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValidationError("Review manifest must be a JSON object.")
    duration = _number(raw.get("duration"), "duration")
    if duration <= 0:
        raise ValidationError("Review duration must be greater than zero.")
    fps = _number(raw.get("fps"), "fps")
    if fps <= 0:
        raise ValidationError("Review fps must be greater than zero.")
    width = _integer(raw.get("width"), "width", 1)
    height = _integer(raw.get("height"), "height", 1)
    title = raw.get("title") or project
    if not isinstance(title, str) or not title.strip():
        raise ValidationError("Review title must be text.")
    manifest: dict[str, Any] = {
        "title": title.strip(),
        "duration": duration,
        "fps": fps,
        "width": width,
        "height": height,
        "cuts": [],
        "effects": [],
        "markers": copy.deepcopy(raw.get("markers") or []),
    }
    if not isinstance(manifest["markers"], list):
        raise ValidationError("markers must be a list.")
    seen: set[str] = set()
    cut_ids: set[str] = set()
    cuts = raw.get("cuts") or []
    if not isinstance(cuts, list):
        raise ValidationError("cuts must be a list.")
    for index, item in enumerate(cuts):
        if not isinstance(item, dict):
            raise ValidationError(f"cuts[{index}] must be an object.")
        ident = _identifier(item.get("id"), f"cuts[{index}].id")
        if ident in seen:
            raise ValidationError(f"Duplicate timeline object id: {ident}")
        seen.add(ident)
        cut_ids.add(ident)
        start = _number(item.get("start"), f"cuts[{index}].start")
        end = _number(item.get("end"), f"cuts[{index}].end")
        if start < 0 or end <= start or end > duration + EPSILON:
            raise ValidationError(f"Cut '{ident}' must satisfy 0 <= start < end <= duration.")
        label = item.get("label") or ident
        if not isinstance(label, str):
            raise ValidationError(f"cuts[{index}].label must be text.")
        entry = {"id": ident, "label": label.strip(), "start": start, "end": end}
        for optional in ("source", "role", "description"):
            if item.get(optional) is not None:
                entry[optional] = str(item[optional])
        manifest["cuts"].append(entry)
    effects = raw.get("effects") or []
    if not isinstance(effects, list):
        raise ValidationError("effects must be a list.")
    for index, item in enumerate(effects):
        if not isinstance(item, dict):
            raise ValidationError(f"effects[{index}] must be an object.")
        ident = _identifier(item.get("id"), f"effects[{index}].id")
        if ident in seen:
            raise ValidationError(f"Duplicate timeline object id: {ident}")
        seen.add(ident)
        kind = item.get("kind")
        if kind not in EFFECT_KINDS:
            raise ValidationError(f"Effect '{ident}' has unsupported kind '{kind}'.")
        start = _number(item.get("start"), f"effects[{index}].start")
        end = _number(item.get("end"), f"effects[{index}].end")
        if start < 0 or end <= start or end > duration + EPSILON:
            raise ValidationError(f"Effect '{ident}' must satisfy 0 <= start < end <= duration.")
        label = item.get("label") or ident
        if not isinstance(label, str):
            raise ValidationError(f"effects[{index}].label must be text.")
        entry = {"id": ident, "label": label.strip(), "kind": kind, "start": start, "end": end}
        if item.get("target_id") is not None:
            target = _identifier(item["target_id"], f"effects[{index}].target_id")
            if target not in cut_ids:
                raise ValidationError(f"Effect '{ident}' targets unknown cut '{target}'.")
            entry["target_id"] = target
        for optional in ("layer", "note"):
            if item.get(optional) is not None:
                entry[optional] = str(item[optional])
        manifest["effects"].append(entry)
    return manifest


class ReviewStore:
    def __init__(self, ws: Workspace, project: str) -> None:
        self.ws = ws
        self.project = project
        self.state_dir = ws.state_dir(project)
        self.reviews_dir = self.state_dir / "reviews"
        self.comments_path = self.reviews_dir / "comments.json"

    def version_dir(self, version: int) -> Path:
        version = _integer(version, "version", 1)
        return self.reviews_dir / f"v{version:03d}"

    def version_numbers(self) -> list[int]:
        if not self.reviews_dir.is_dir():
            return []
        numbers = []
        for entry in self.reviews_dir.iterdir():
            match = VERSION_DIR_RE.fullmatch(entry.name)
            if match and entry.is_dir():
                numbers.append(int(match.group(1)))
        return sorted(numbers)

    def current_version(self) -> int | None:
        numbers = self.version_numbers()
        return numbers[-1] if numbers else None

    def review_video_path(self, version: int | None = None) -> Path:
        version = self._resolve_version(version)
        return self.version_dir(version) / "review.mp4"

    def _resolve_version(self, version: int | None) -> int:
        if version is None:
            current = self.current_version()
            if current is None:
                raise ValidationError(f"No review version has been published for '{self.project}'.")
            return current
        return _integer(version, "version", 1)

    @contextmanager
    def _publish_lock(self) -> Iterator[None]:
        self.reviews_dir.mkdir(parents=True, exist_ok=True)
        local = _thread_lock(str((self.reviews_dir / ".publish.lock").resolve()))
        with local:
            with (self.reviews_dir / ".publish.lock").open("a+", encoding="utf-8") as handle:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

    def publish_version(self, version: int, video_src: Path, manifest: dict[str, Any]) -> dict[str, Any]:
        version = _integer(version, "version", 1)
        src = Path(video_src)
        if not src.is_file() or src.stat().st_size == 0:
            raise ValidationError("Review video must be an existing non-empty file.")
        normalized = validate_manifest(manifest, self.project)
        with self._publish_lock():
            target = self.version_dir(version)
            if target.exists():
                raise ValidationError(f"Review version {version} already exists; publish a new version instead of overwriting.")
            staging = Path(tempfile.mkdtemp(prefix=f".v{version:03d}.", dir=self.reviews_dir))
            try:
                shutil.copyfile(src, staging / "review.mp4")
                published = {"schema_version": 1, "project": self.project, "version": version, "video": "review.mp4", "published_at": utc_now(), **normalized}
                atomic_write_json(staging / "manifest.json", published)
                os.replace(staging, target)
            finally:
                if staging.exists():
                    shutil.rmtree(staging, ignore_errors=True)
            self._update_run()
        return published

    def _update_run(self) -> None:
        latest = self.current_version()
        if latest is None:
            raise ValidationError("Cannot update run state: no review version is published.")
        run_path = self.state_dir / "run.json"
        now = utc_now()
        run: dict[str, Any] = {}
        if run_path.is_file():
            try:
                run = json.loads(run_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                run = {}
        run.setdefault("schema_version", 1)
        run.setdefault("project", self.project)
        run.setdefault("created_at", now)
        run["updated_at"] = now
        run["current_version"] = latest
        run["review"] = {
            "current_version": latest,
            "video": f"reviews/v{latest:03d}/review.mp4",
            "manifest": f"reviews/v{latest:03d}/manifest.json",
            "status": "awaiting_human_review",
        }
        atomic_write_json(run_path, run)

    def load_manifest(self, version: int | None = None) -> dict[str, Any]:
        version = self._resolve_version(version)
        path = self.version_dir(version) / "manifest.json"
        if not path.is_file():
            raise ValidationError(f"Review version {version} does not exist.")
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValidationError(f"Review manifest for version {version} is corrupt.") from exc

    @contextmanager
    def _locked(self) -> Iterator[None]:
        self.reviews_dir.mkdir(parents=True, exist_ok=True)
        local = _thread_lock(str(self.comments_path.resolve()))
        with local:
            with (self.reviews_dir / ".comments.lock").open("a+", encoding="utf-8") as handle:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

    def _read_comments_unlocked(self) -> dict[str, Any]:
        if not self.comments_path.is_file():
            return {"schema_version": 1, "comments": []}
        try:
            data = json.loads(self.comments_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValidationError("Comments store is corrupt; refusing to overwrite it.") from exc
        if not isinstance(data, dict) or not isinstance(data.get("comments"), list):
            raise ValidationError("Comments store has an invalid shape.")
        return data

    def _write_comments_unlocked(self, data: dict[str, Any]) -> None:
        data["schema_version"] = 1
        data["updated_at"] = utc_now()
        atomic_write_json(self.comments_path, data)

    def _find(self, comments: list[dict[str, Any]], comment_id: str) -> dict[str, Any]:
        for row in comments:
            if row.get("id") == comment_id:
                return row
        raise ValidationError(f"Unknown comment id: {comment_id}")

    def _frame_number(self, value: Any, start: float, manifest: dict[str, Any]) -> int:
        frame = _number(value, "anchor.frame")
        if not frame.is_integer():
            raise ValidationError("anchor.frame must be a whole frame number.")
        whole = int(frame)
        max_frame = int(math.floor(float(manifest["duration"]) * float(manifest["fps"]) + EPSILON))
        if whole < 0 or whole > max_frame:
            raise ValidationError("anchor.frame is outside the review duration.")
        expected = int(math.floor(start * float(manifest["fps"]) + 0.5))
        if abs(whole - expected) > 1:
            raise ValidationError("anchor.frame is not consistent with the anchor start time.")
        return whole

    def _normalize_anchor(self, anchor: Any, manifest: dict[str, Any]) -> dict[str, Any]:
        duration = float(manifest["duration"])
        if anchor is None:
            return {"kind": "general", "start": 0.0, "end": duration, "label": "General"}
        if not isinstance(anchor, dict):
            raise ValidationError("Comment anchor must be an object.")
        kind = anchor.get("kind", "moment")
        if kind not in ANCHOR_KINDS:
            raise ValidationError(f"Anchor kind must be one of: {', '.join(sorted(ANCHOR_KINDS))}")
        if kind == "general":
            start = _number(anchor.get("start", 0.0), "anchor.start")
            end = _number(anchor.get("end", duration), "anchor.end")
            if start < 0 or end < start or end > duration + EPSILON:
                raise ValidationError("General comment range is outside the review duration.")
            return {"kind": "general", "start": start, "end": end, "label": str(anchor.get("label") or "General")[:200]}
        if kind == "moment":
            start = _number(anchor.get("start"), "anchor.start")
            end = _number(anchor.get("end", start), "anchor.end")
            if start < 0 or end < start or end > duration + EPSILON:
                raise ValidationError("Moment anchor is outside the review duration or ends before it starts.")
            result: dict[str, Any] = {"kind": "moment", "start": start, "end": end}
            if anchor.get("frame") is not None:
                result["frame"] = self._frame_number(anchor["frame"], start, manifest)
            if anchor.get("label"):
                result["label"] = str(anchor["label"])[:200]
            return result
        target_id = _identifier(anchor.get("target_id"), "anchor.target_id")
        collection = manifest["cuts"] if kind == "cut" else manifest["effects"]
        target = next((item for item in collection if item["id"] == target_id), None)
        if target is None:
            raise ValidationError(f"No {kind} named '{target_id}' exists in this review version.")
        start = _number(anchor.get("start", target["start"]), "anchor.start")
        end = _number(anchor.get("end", target["end"]), "anchor.end")
        if start < 0 or end <= start or end > duration + EPSILON:
            raise ValidationError("Anchored target range is invalid for this review duration.")
        result = {"kind": kind, "start": start, "end": end, "target_id": target_id, "label": target["label"]}
        if anchor.get("frame") is not None:
            result["frame"] = self._frame_number(anchor["frame"], start, manifest)
        return result

    def add_comment(self, version: int, author: str, body: str, anchor: dict[str, Any] | None = None, parent_id: str | None = None) -> dict[str, Any]:
        if author not in AUTHORS:
            raise ValidationError("Comment author must be 'user' or 'editor'.")
        cleaned = _validate_body(body)
        version = _integer(version, "version", 1)
        manifest = self.load_manifest(version)
        with self._locked():
            data = self._read_comments_unlocked()
            comments = data["comments"]
            if parent_id is not None:
                if not isinstance(parent_id, str):
                    raise ValidationError("parent_id must be text.")
                parent = self._find(comments, parent_id)
                if parent.get("parent_id") is not None:
                    raise ValidationError("Replies can only attach to a top-level comment.")
                if parent.get("version") != version:
                    raise ValidationError("A reply must belong to the same review version as its parent.")
                normalized_anchor = copy.deepcopy(parent["anchor"])
            else:
                normalized_anchor = self._normalize_anchor(anchor, manifest)
            now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            row: dict[str, Any] = {
                "id": f"c_{now}_{uuid.uuid4().hex[:8]}",
                "version": version,
                "parent_id": parent_id,
                "author": author,
                "body": cleaned,
                "anchor": normalized_anchor,
                "status": "open",
                "created_at": utc_now(),
                "updated_at": utc_now(),
                "resolution_note": None,
                "resolved_at": None,
            }
            comments.append(row)
            self._write_comments_unlocked(data)
            return copy.deepcopy(row)

    def get_comment(self, comment_id: str) -> dict[str, Any]:
        data = self._read_comments_unlocked()
        return copy.deepcopy(self._find(data["comments"], comment_id))

    def update_comment(self, comment_id: str, *, body: str | None = None, status: str | None = None, author: str = "user", resolution_note: str | None = None) -> dict[str, Any]:
        if author not in AUTHORS:
            raise ValidationError("Comment author must be 'user' or 'editor'.")
        if status is not None and status not in STATUSES:
            raise ValidationError(f"Status must be one of: {', '.join(sorted(STATUSES))}")
        new_body = _validate_body(body) if body is not None else None
        new_note = _validate_body(resolution_note, field="Resolution note", max_chars=MAX_NOTE_CHARS) if resolution_note is not None else None
        with self._locked():
            data = self._read_comments_unlocked()
            row = self._find(data["comments"], comment_id)
            if new_body is not None and row["author"] != author:
                raise ValidationError("Only the author of a comment may edit its text.")
            if row.get("parent_id") is not None and status is not None:
                raise ValidationError("Replies inherit their thread status; resolve the top-level comment instead.")
            now = utc_now()
            if new_body is not None:
                row["body"] = new_body
                row["updated_at"] = now
            if status is not None:
                row["status"] = status
                row["updated_at"] = now
                if status == "open":
                    row["resolved_at"] = None
                    row["resolution_note"] = None
                else:
                    row["resolved_at"] = now
                    if new_note is not None:
                        row["resolution_note"] = new_note
            elif new_note is not None:
                row["resolution_note"] = new_note
                row["updated_at"] = now
            self._write_comments_unlocked(data)
            return copy.deepcopy(row)

    def resolve_comment(self, comment_id: str, note: str | None = None, status: str = "resolved") -> dict[str, Any]:
        if status == "open":
            raise ValidationError("Resolve status must be 'resolved' or 'wontfix'.")
        return self.update_comment(comment_id, status=status, author="editor", resolution_note=note)

    def list_comments(self, version: int | None = None, status: str | None = None, include_outdated: bool = True) -> list[dict[str, Any]]:
        if status is not None and status not in STATUSES:
            raise ValidationError(f"Status must be one of: {', '.join(sorted(STATUSES))}")
        if version is not None:
            version = _integer(version, "version", 1)
        rows = self._read_comments_unlocked()["comments"]
        current = self.current_version()
        top_status = {row["id"]: row.get("status") for row in rows if row.get("parent_id") is None}
        result: list[dict[str, Any]] = []
        for row in rows:
            flagged = copy.deepcopy(row)
            flagged["outdated"] = bool(current is not None and row.get("version") != current)
            effective_status = top_status.get(row.get("parent_id"), row.get("status")) if row.get("parent_id") is not None else row.get("status")
            flagged["thread_status"] = effective_status
            if version is not None and row.get("version") != version:
                continue
            if status is not None and effective_status != status:
                continue
            if not include_outdated and flagged["outdated"]:
                continue
            result.append(flagged)
        return result

    def summary(self, version: int | None = None) -> dict[str, Any]:
        current = self.current_version()
        rows = self.list_comments()
        counts = {key: 0 for key in ("open", "resolved", "wontfix", "outdated")}
        for row in rows:
            if row.get("parent_id") is None and row.get("status") in counts:
                counts[row["status"]] += 1
            if row.get("parent_id") is None and row.get("outdated"):
                counts["outdated"] += 1
        target_version = version if version is not None else current
        open_threads = [row for row in rows if row.get("parent_id") is None and row.get("status") == "open" and (target_version is None or row.get("version") == target_version)]
        return {"project": self.project, "current_version": current, "version": target_version, "counts": counts, "open": open_threads}
