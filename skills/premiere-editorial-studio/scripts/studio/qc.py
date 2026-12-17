from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .analysis import _loudness, _silences
from .errors import CapabilityError, ValidationError
from .media import probe_media, require_binary
from .util import sha256_file, utc_now


def _intervals(ffmpeg: str, path: Path, args: list[str], start_key: str, end_key: str) -> list[dict[str, float]]:
    proc = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path), *args, "-an", "-f", "null", "-"], capture_output=True, text=True, timeout=180)
    if proc.returncode != 0:
        return []
    starts = [float(x) for x in re.findall(rf"{start_key}:\s*(-?[0-9.]+)", proc.stderr)]
    ends = [float(x) for x in re.findall(rf"{end_key}:\s*([0-9.]+)", proc.stderr)]
    spans = []
    for index, start in enumerate(starts):
        if index < len(ends) and ends[index] > start:
            spans.append({"start_s": round(start, 3), "end_s": round(ends[index], 3)})
    return spans


def inspect_export(path: Path | str, *, expected_width: int | None = None, expected_height: int | None = None, expected_fps: float | None = None, expected_duration_s: float | None = None, duration_tolerance_s: float = 0.12, target_lufs: float | None = None, tolerance_lu: float = 2.0, max_true_peak_dbfs: float = -1.0, require_audio: bool = True) -> dict[str, Any]:
    path = Path(path).expanduser()
    if not path.is_file():
        raise ValidationError(f"Export file not found: {path}")
    ffmpeg = require_binary("ffmpeg"); require_binary("ffprobe")
    probe = probe_media(path)
    video = probe["video"][0] if probe.get("video") else None
    audio = probe["audio"][0] if probe.get("audio") else None
    checks: list[dict[str, Any]] = []; blockers: list[dict[str, str]] = []; warnings: list[str] = []
    def check(ident: str, ok: bool, detail: str, *, blocking: bool = True) -> None:
        checks.append({"id": ident, "ok": bool(ok), "blocking": blocking, "detail": detail})
        if not ok and blocking: blockers.append({"id": ident, "detail": detail})
        elif not ok and not blocking: warnings.append(detail)
    check("playable", True, f"ffprobe parsed {probe.get('container')} ({path.stat().st_size} bytes)")
    check("video_stream", video is not None, f"video codec {video.get('codec')}" if video else "no video stream found")
    actual_audio_ok = (audio is not None) if require_audio else True
    check("audio_stream", actual_audio_ok, f"audio codec {audio.get('codec')} {audio.get('sample_rate')} Hz {audio.get('channels')} ch" if audio else ("no audio stream (required)" if require_audio else "silent master allowed by caller"))
    width = video.get("width") if video else None; height = video.get("height") if video else None; fps = video.get("fps") if video else None; duration = probe.get("duration_s")
    if expected_width is not None:
        check("width", width == expected_width, f"measured {width}px, expected {expected_width}px")
    if expected_height is not None:
        check("height", height == expected_height, f"measured {height}px, expected {expected_height}px")
    if expected_fps is not None:
        check("fps", bool(fps is not None and abs(float(fps) - float(expected_fps)) <= 0.02), f"measured {fps} fps, expected {expected_fps} fps")
    if expected_duration_s is not None:
        check("duration", bool(duration is not None and abs(float(duration) - float(expected_duration_s)) <= duration_tolerance_s), f"measured {duration}s, expected {expected_duration_s}s ± {duration_tolerance_s}s")
    loudness: dict[str, Any] | None = None; silences: list[dict[str, float]] = []; black: list[dict[str, float]] = []; freeze: list[dict[str, float]] = []
    if audio is not None:
        try:
            loudness = _loudness(ffmpeg, path)
        except Exception as exc:
            loudness = None; warnings.append(f"Loudness measurement failed: {exc}")
        peak = loudness.get("true_peak_dbfs") if loudness else None
        check("true_peak", bool(peak is not None and peak <= max_true_peak_dbfs + 0.0001), f"measured true peak {peak} dBFS, guardrail ≤ {max_true_peak_dbfs} dBTP" if peak is not None else "true peak could not be measured")
        check("loudness", bool(loudness and loudness.get("integrated_lufs") is not None), f"measured {loudness.get('integrated_lufs') if loudness else None} LUFS integrated, range {loudness.get('loudness_range_lu') if loudness else None} LU")
        if target_lufs is not None:
            actual_lufs = loudness.get("integrated_lufs") if loudness else None
            check("loudness_target", bool(actual_lufs is not None and abs(float(actual_lufs) - float(target_lufs)) <= tolerance_lu), f"measured {actual_lufs} LUFS, target {target_lufs} ± {tolerance_lu} LU")
        else:
            warnings.append("No integrated loudness target supplied; loudness target was not gated. Set a platform-appropriate target before calling a real release mastered.")
        try:
            silences = _silences(ffmpeg, path)
        except Exception as exc:
            warnings.append(f"Silence scan failed: {exc}")
    elif require_audio:
        check("true_peak", False, "no audio stream, so true peak cannot pass")
        check("loudness", False, "no audio stream, so integrated loudness cannot pass")
    try:
        black = _intervals(ffmpeg, path, ["-vf", "blackdetect=d=0.3:pic_th=0.98"], "black_start", "black_end")
        freeze = _intervals(ffmpeg, path, ["-vf", "freezedetect=n=-60dB:d=0.5"], "freeze_start", "freeze_end")
    except Exception as exc:
        warnings.append(f"Black/freeze scan failed: {exc}")
    if black: warnings.append(f"Detected {len(black)} black interval(s); review frames to decide whether intentional.")
    if freeze: warnings.append(f"Detected {len(freeze)} frozen interval(s); review whether intentional (still card/photo hold is valid).")
    passed = not blockers
    notes = ["Automated technical QC does not replace human review of sound, performance, taste or final creative approval."]
    if silences: notes.append(f"Detected {len(silences)} silence span(s) below −40 dB for ≥0.25 s; intentional pauses and music gaps may be valid.")
    return {
        "schema_version": 1, "generated_at": utc_now(), "passed": passed, "status": "passed" if passed else "failed", "exit_code": 0 if passed else 1,
        "file": {"path": str(path.resolve()), "name": path.name, "size_bytes": path.stat().st_size, "sha256": sha256_file(path)},
        "measured": {"container": probe.get("container"), "width": width, "height": height, "fps": fps, "duration_s": duration, "video_codec": video.get("codec") if video else None, "audio_codec": audio.get("codec") if audio else None, "sample_rate": audio.get("sample_rate") if audio else None, "channels": audio.get("channels") if audio else None},
        "target": {"width": expected_width, "height": expected_height, "fps": expected_fps, "duration_s": expected_duration_s, "duration_tolerance_s": duration_tolerance_s, "loudness_lufs": target_lufs, "tolerance_lu": tolerance_lu, "max_true_peak_dbfs": max_true_peak_dbfs},
        "loudness": loudness, "silences": silences, "black_intervals": black, "freeze_intervals": freeze, "checks": checks, "blockers": blockers, "warnings": warnings, "notes": notes,
    }


def render_qc_markdown(report: dict[str, Any], *, project: str = "", title: str | None = None) -> str:
    measured = report["measured"]; loudness = report.get("loudness") or {}; lines = ["# QC Report — " + (title or project or report["file"]["name"]), ""]
    lines += [f"**Status:** {'PASS' if report['passed'] else 'FAIL'} — automated technical QC", f"**Generated:** {report['generated_at']}", ""]
    lines += ["Automated checks never certify taste, performance or world-class quality. Human review of the rendered export with sound remains required before publication.", ""]
    lines += ["## Measured file", "", f"- File: `{report['file']['name']}`", f"- Dimensions: {measured.get('width')}×{measured.get('height')}", f"- Frame rate: {measured.get('fps')} fps", f"- Duration: {measured.get('duration_s')} s", f"- Video: {measured.get('video_codec')} · Audio: {measured.get('audio_codec')} {measured.get('sample_rate')} Hz · {measured.get('channels')} channel(s)", f"- SHA-256: `{report['file']['sha256']}`", f"- Size: {report['file']['size_bytes']} bytes", ""]
    lines += ["## Loudness & levels", ""]
    if loudness: lines += [f"- Integrated loudness: {loudness.get('integrated_lufs')} LUFS", f"- Loudness range: {loudness.get('loudness_range_lu')} LU", f"- True peak: {loudness.get('true_peak_dbfs')} dBFS", ""]
    else: lines += ["- No audio measurement available.", ""]
    lines += ["## Checks", "", "| Check | Result | Detail |", "|---|---|---|"]
    for c in report["checks"]: lines.append(f"| {c['id']} | {'PASS' if c['ok'] else ('FAIL' if c['blocking'] else 'WARN')} | {c['detail'].replace('|', '/')} |")
    lines += ["", "## Blockers", ""] + ([f"- **{b['id']}:** {b['detail']}" for b in report["blockers"]] or ["- None."])
    lines += ["", "## Warnings & review notes", ""] + ([f"- {w}" for w in report["warnings"]] + [f"- {n}" for n in report["notes"]] or ["- None."]) + [""]
    return "\n".join(lines)
