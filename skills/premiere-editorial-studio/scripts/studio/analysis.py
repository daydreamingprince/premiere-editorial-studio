from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .inventory import inspect_project
from .media import require_binary
from .util import atomic_write_json, utc_now
from .workspace import Workspace


def _run(cmd: list[str], timeout: int = 180) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def _parse_loudness(output: str) -> dict[str, float | None]:
    summary = output.rsplit("Summary:", 1)[-1]
    def grab(pattern: str) -> float | None:
        match = re.search(pattern, summary)
        return float(match.group(1)) if match else None
    return {
        "integrated_lufs": grab(r"I:\s+(-?\d+(?:\.\d+)?)\s+LUFS"),
        "loudness_range_lu": grab(r"LRA:\s+(-?\d+(?:\.\d+)?)\s+LU"),
        "true_peak_dbfs": grab(r"Peak:\s+(-?\d+(?:\.\d+)?)\s+dBFS"),
    }


def _loudness(ffmpeg: str, path: Path) -> dict[str, float | None]:
    proc = _run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-vn", "-filter_complex", "ebur128=peak=true", "-f", "null", "-"])
    if proc.returncode != 0:
        raise RuntimeError("loudness analysis failed")
    return _parse_loudness(proc.stderr)


def _silences(ffmpeg: str, path: Path, noise_db: float = -40.0, min_s: float = 0.25) -> list[dict[str, float]]:
    proc = _run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", f"silencedetect=noise={noise_db}dB:d={min_s}", "-f", "null", "-"])
    if proc.returncode != 0:
        raise RuntimeError("silence analysis failed")
    starts = [float(x) for x in re.findall(r"silence_start:\s*(-?[0-9.]+)", proc.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([0-9.]+)", proc.stderr)]
    result = []
    for i, start in enumerate(starts):
        end = ends[i] if i < len(ends) else None
        if end is not None and end > start:
            result.append({"start_s": round(start, 3), "end_s": round(end, 3)})
    return result


def _scene_candidates(ffmpeg: str, path: Path, threshold: float = 0.30) -> list[float]:
    proc = _run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-an", "-vf", f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"])
    if proc.returncode != 0:
        raise RuntimeError("scene analysis failed")
    values = sorted({round(float(x), 3) for x in re.findall(r"pts_time:([0-9.]+)", proc.stderr)})
    return [v for v in values if v > 0]


def _contact_sheet(ffmpeg: str, path: Path, out: Path, duration: float | None, fps: float | None) -> bool:
    interval = max((duration or 12.0) / 12.0, 0.25)
    sample_fps = max(1.0 / interval, 0.1)
    out.parent.mkdir(parents=True, exist_ok=True)
    vf = (f"fps={sample_fps:.4f},scale=240:180:force_original_aspect_ratio=decrease,"
          "pad=240:180:(ow-iw)/2:(oh-ih)/2:color=0x111827,tile=4x3:padding=2:margin=2:color=0x111827")
    proc = _run([ffmpeg, "-v", "error", "-y", "-i", str(path), "-vf", vf, "-frames:v", "1", "-q:v", "3", str(out)])
    return proc.returncode == 0 and out.is_file() and out.stat().st_size > 0


def analyze_project(ws: Workspace, project: str) -> dict[str, Any]:
    inventory = inspect_project(ws, project)
    state = ws.state_dir(project)
    ffmpeg = require_binary("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    evidence_dir = state / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    source = ws.source_dir(project)
    evidence_assets: dict[str, Any] = {}
    video_ids: list[str] = []
    notes: list[str] = []
    for asset in inventory["assets"]:
        kind = asset.get("media_kind")
        if kind not in {"video", "audio"}:
            continue
        path = source / asset["path"]
        probe = asset.get("probe")
        record: dict[str, Any] = {"analysis_notes": []}
        if kind == "video":
            video_ids.append(asset["asset_id"])
            duration = (probe or {}).get("duration_s")
            fps = ((probe or {}).get("video") or [{}])[0].get("fps")
            out = evidence_dir / "contact_sheets" / f"{asset['asset_id']}.jpg"
            try:
                if _contact_sheet(ffmpeg, path, out, duration, fps):
                    record["contact_sheet"] = out.relative_to(state).as_posix()
                else:
                    record["analysis_notes"].append("Contact sheet could not be rendered.")
            except Exception as exc:
                record["analysis_notes"].append(f"Contact sheet failed: {exc}")
            try:
                record["scene_candidates_s"] = _scene_candidates(ffmpeg, path)
            except Exception as exc:
                record["scene_candidates_s"] = []
                record["analysis_notes"].append(f"Scene scan failed: {exc}")
        has_audio = bool((probe or {}).get("audio")) or kind == "audio"
        if has_audio:
            try:
                record["loudness"] = _loudness(ffmpeg, path)
            except Exception as exc:
                record["loudness"] = None
                record["analysis_notes"].append(f"Loudness scan failed: {exc}")
            try:
                record["silences"] = _silences(ffmpeg, path)
            except Exception as exc:
                record["silences"] = []
                record["analysis_notes"].append(f"Silence scan failed: {exc}")
        else:
            record.setdefault("loudness", None)
            record.setdefault("silences", [])
            record.setdefault("scene_candidates_s", [])
        evidence_assets[asset["asset_id"]] = record
        notes.extend(f"{asset['asset_id']}: {n}" for n in record.get("analysis_notes", []))
    result: dict[str, Any] = {
        "schema_version": 1,
        "project": project,
        "generated_at": utc_now(),
        "video_asset_ids": video_ids,
        "assets": evidence_assets,
        "capabilities": {
            "ffprobe": {"available": bool(ffprobe)},
            "ffmpeg": {"available": bool(ffmpeg)},
            "asr": {"available": False, "reason": "No local transcription backend is configured in the core toolkit. Supply a transcript or enable an approved speech adapter."},
        },
        "warnings": notes,
        "notes": ["Scene times and silence spans are technical candidates, not editorial cuts or proof of speech quality."],
    }
    atomic_write_json(evidence_dir / "analysis.json", result)
    return result
