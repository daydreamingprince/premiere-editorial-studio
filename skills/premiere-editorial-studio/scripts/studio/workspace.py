from __future__ import annotations

import os
import platform as platform_module
import plistlib
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .errors import ValidationError


def validate_project_name(name: str) -> str:
    if not isinstance(name, str):
        raise ValidationError("Project name must be text.")
    cleaned = name.strip()
    if not cleaned:
        raise ValidationError("Project name cannot be empty.")
    if len(cleaned) > 120:
        raise ValidationError("Project name must be 120 characters or fewer.")
    if cleaned in {".", ".."} or "/" in cleaned or "\\" in cleaned:
        raise ValidationError("Project name cannot contain path separators or dot segments.")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        raise ValidationError("Project name cannot contain control characters.")
    return cleaned


@dataclass(frozen=True)
class Workspace:
    root: Path

    def __post_init__(self) -> None:
        object.__setattr__(self, "root", Path(self.root).expanduser().resolve())

    def _safe_child(self, base: str, name: str) -> Path:
        cleaned = validate_project_name(name)
        base_root = (self.root / base).resolve(strict=False)
        if not base_root.is_relative_to(self.root):
            raise ValidationError("Workspace subdirectory resolves outside the workspace root.")
        candidate = (base_root / cleaned).resolve(strict=False)
        try:
            candidate.relative_to(base_root)
        except ValueError as exc:
            raise ValidationError("Project path escapes its allowed workspace directory.") from exc
        if candidate.parent != base_root or not candidate.is_relative_to(self.root):
            raise ValidationError("Project path must be a direct, contained child of its workspace directory.")
        return candidate

    def source_dir(self, project: str) -> Path:
        return self._safe_child("unedited", project)

    def finished_dir(self, project: str) -> Path:
        return self._safe_child("finished", project)

    def studio_dir(self) -> Path:
        return self.root / ".studio"

    def state_dir(self, project: str) -> Path:
        return self._safe_child(".studio/projects", project)

    def knowledge_dir(self) -> Path:
        base = (self.root / ".studio" / "knowledge").resolve(strict=False)
        if not base.is_relative_to(self.root):
            raise ValidationError("Workspace knowledge directory resolves outside the workspace root.")
        return base

    def ensure_state(self, project: str) -> Path:
        state = self.state_dir(project)
        projects_base = (self.root / ".studio" / "projects").resolve(strict=False)
        if not projects_base.is_relative_to(self.root):
            raise ValidationError("Workspace state directory resolves outside the workspace root.")
        projects_base.mkdir(parents=True, exist_ok=True)
        state.mkdir(parents=True, exist_ok=True)
        return state


def _premiere_status(apps_dir: Path) -> dict[str, Any]:
    app = apps_dir / "Adobe Premiere Pro 2026" / "Adobe Premiere Pro 2026.app"
    plist = app / "Contents" / "Info.plist"
    status: dict[str, Any] = {"installed": False, "version": None, "path": str(app)}
    if plist.is_file():
        try:
            with plist.open("rb") as handle:
                info = plistlib.load(handle)
            status.update(installed=True, version=str(info.get("CFBundleShortVersionString", "unknown")))
        except Exception as exc:
            status["error"] = f"Could not read Premiere metadata: {exc}"
    return status


def doctor(root: Path | str = ".", apps_dir: Path | str | None = None) -> dict[str, Any]:
    root_path = Path(root).resolve()
    apps = Path(apps_dir) if apps_dir is not None else Path("/Applications")
    tools = {name: shutil.which(name) for name in ("ffmpeg", "ffprobe", "git", "uv", "node")}
    premiere = _premiere_status(apps)
    result: dict[str, Any] = {
        "schema_version": 1,
        "workspace": str(root_path),
        "platform": platform_module.platform(),
        "python": platform_module.python_version(),
        "tools": tools,
        "premiere": premiere,
        "notes": [
            "Doctor is read-only. It does not prove Computer Use, bridge connectivity, or live editing capability.",
            "Core inspection/review needs only Python and FFmpeg/FFprobe.",
        ],
    }
    result["ok"] = bool(tools.get("ffmpeg") and tools.get("ffprobe"))
    return result
