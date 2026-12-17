from __future__ import annotations

import os
import plistlib
from pathlib import Path
from typing import Any


def _premiere(apps_dir: Path) -> dict[str, Any]:
    app = apps_dir / "Adobe Premiere Pro 2026" / "Adobe Premiere Pro 2026.app"
    plist = app / "Contents" / "Info.plist"
    info: dict[str, Any] = {"installed": False, "version": None, "path": str(app)}
    if plist.is_file():
        try:
            with plist.open("rb") as handle:
                data = plistlib.load(handle)
            info.update(installed=True, version=str(data.get("CFBundleShortVersionString", "unknown")))
        except Exception as exc:
            info["error"] = f"Could not read Info.plist: {exc}"
    return info


def runtime_status(apps_dir: Path | str | None = None, bridge_cli: Path | str | None = None) -> dict[str, Any]:
    apps = Path(apps_dir) if apps_dir is not None else Path("/Applications")
    if bridge_cli is None:
        env_path = os.environ.get("STUDIO_BRIDGE_CLI")
        if env_path:
            bridge_cli = Path(env_path).expanduser()
    bridge_path = Path(bridge_cli) if bridge_cli is not None else None
    bridge_configured = bool(bridge_path and bridge_path.is_file() and os.access(bridge_path, os.X_OK))
    premiere = _premiere(apps)
    return {
        "schema_version": 1,
        "premiere": premiere,
        "computer_use": {
            "status": "host_tool_only",
            "verifiable_from_cli": False,
            "note": "Computer Use is provided by the agent host, not this CLI. Live observations from the current spike are recorded in docs/development/runtime-spike.md; no CLI call can certify them.",
        },
        "bridge": {
            "configured": bridge_configured,
            "path": str(bridge_path) if bridge_configured else None,
            "runtime_verified": False,
            "note": "A configured binary is not proof of connectivity or reliable edits. Connection, permissions and operations must be tested on this host with a disposable project.",
        },
        "capabilities": {
            "inspect": {"implemented": True, "offline": True},
            "analyze": {"implemented": True, "offline": True, "asr": False},
            "brief_profiles_lessons": {"implemented": True, "offline": True},
            "review_room": {"implemented": True, "offline": True},
            "premiere_assembly": {
                "implemented": True,
                "verified_in_disposable_spike": True,
                "requires": "Approved pinned bridge configured via STUDIO_BRIDGE_CLI and an already-open expected staging project for live execution; dry-run works offline.",
                "supported": ["import unique shots", "create footage-derived sequence", "clear scratch template", "batch place full/trimmed ranges on single or layered tracks with gaps and audio-link control", "verify video/audio readback including source ranges", "save project only after readback"],
            },
            "premiere_timeline_editing": {
                "implemented": False,
                "verified": False,
                "reason": "Automatic Premiere timeline editing and export are not yet runtime-verified. Use Computer Use/manual Premiere operation or report the capability gap; FFmpeg is QC/evidence only.",
            },
            "delivery_packager": {"implemented": False},
            "overlay_forge": {"implemented": False},
        },
        "warnings": [
            "Presence of a binary is not live verification; only a readback-confirmed disposable-project test counts.",
            "The user's unrelated open Premiere projects are never a test target.",
        ],
    }