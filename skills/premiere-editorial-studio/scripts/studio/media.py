from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .errors import CapabilityError, ValidationError


def require_binary(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise CapabilityError(f"Required local tool '{name}' was not found on PATH. Install it or ask the user to enable it.")
    return found


def _fraction_to_float(value: str | None) -> float | None:
    if not value:
        return None
    try:
        if "/" in value:
            num, den = value.split("/", 1)
            return round(float(num) / float(den), 6) if float(den) else None
        return float(value)
    except (ValueError, ZeroDivisionError):
        return None


def _optional_int(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def probe_media(path: Path) -> dict[str, Any]:
    path = Path(path).resolve()
    if not path.is_file():
        raise ValidationError(f"Media file not found: {path.name}")
    ffprobe = require_binary("ffprobe")
    proc = subprocess.run([ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)], capture_output=True, text=True, timeout=90)
    if proc.returncode != 0:
        detail = (proc.stderr or "ffprobe could not parse this file").strip().splitlines()[-1][:240]
        raise ValidationError(f"Could not probe media '{path.name}': {detail}")
    try:
        raw = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise ValidationError(f"ffprobe returned invalid metadata for '{path.name}'.") from exc
    fmt = raw.get("format", {})
    duration = None
    try:
        duration = round(float(fmt.get("duration")), 6) if fmt.get("duration") is not None else None
    except (TypeError, ValueError):
        duration = None
    videos: list[dict[str, Any]] = []
    audios: list[dict[str, Any]] = []
    for stream in raw.get("streams", []):
        if stream.get("codec_type") == "video":
            videos.append({
                "index": stream.get("index"),
                "codec": stream.get("codec_name"),
                "width": _optional_int(stream.get("width")),
                "height": _optional_int(stream.get("height")),
                "fps": _fraction_to_float(stream.get("avg_frame_rate") or stream.get("r_frame_rate")),
                "pix_fmt": stream.get("pix_fmt"),
                "color_space": stream.get("color_space"),
                "sample_aspect_ratio": stream.get("sample_aspect_ratio"),
            })
        elif stream.get("codec_type") == "audio":
            audios.append({
                "index": stream.get("index"),
                "codec": stream.get("codec_name"),
                "sample_rate": _optional_int(stream.get("sample_rate")),
                "channels": _optional_int(stream.get("channels")),
                "channel_layout": stream.get("channel_layout"),
                "bit_rate": _optional_int(stream.get("bit_rate")),
            })
    if not videos and not audios:
        raise ValidationError(f"'{path.name}' has no video or audio streams.")
    return {
        "container": fmt.get("format_name"),
        "duration_s": duration,
        "size_bytes": _optional_int(fmt.get("size")),
        "bit_rate": _optional_int(fmt.get("bit_rate")),
        "video": videos,
        "audio": audios,
    }
