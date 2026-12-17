from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from .bridge import BridgeError, PremiereBridge
from .errors import ValidationError
from .media import probe_media
from .util import atomic_write_json, utc_now
from .workspace import Workspace

ALLOWED_PLAN_KEYS = {"schema_version", "sequence_name", "shots"}
ALLOWED_SHOT_KEYS = {"source"}


def _load_plan_dict(plan: dict[str, Any] | Path | str) -> dict[str, Any]:
    if isinstance(plan, (str, Path)):
        path = Path(plan)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValidationError(f"Could not read assembly plan: {exc}") from exc
    else:
        data = plan
    if not isinstance(data, dict):
        raise ValidationError("Assembly plan must be a JSON object.")
    unknown = set(data) - ALLOWED_PLAN_KEYS
    if unknown:
        raise ValidationError(f"Unknown assembly plan fields: {', '.join(sorted(unknown))}")
    if data.get("schema_version") != 1:
        raise ValidationError("Assembly plan schema_version must be 1.")
    return data


def load_assembly_plan(ws: Workspace, project: str, plan: dict[str, Any] | Path | str) -> dict[str, Any]:
    data = _load_plan_dict(plan)
    name = data.get("sequence_name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120 or any(ord(ch) < 32 for ch in name):
        raise ValidationError("sequence_name must be non-empty text, up to 120 characters, without control characters.")
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ValidationError("Assembly plan needs a non-empty 'shots' list.")
    if len(shots) > 250:
        raise ValidationError("Assembly plan is limited to 250 shots in this version.")
    source_root = ws.source_dir(project)
    if not source_root.is_dir():
        raise ValidationError(f"Input folder 'unedited/{project}/' does not exist.")
    normalized_shots: list[dict[str, Any]] = []
    for index, shot in enumerate(shots):
        if not isinstance(shot, dict):
            raise ValidationError(f"shots[{index}] must be an object.")
        unknown = set(shot) - ALLOWED_SHOT_KEYS
        if unknown:
            extra_hint = " Source ranges/trims are not supported by the verified append-only assembly executor yet." if any(k in unknown for k in {"source_in_s", "source_out_s", "trim", "in", "out"}) else ""
            raise ValidationError(f"shots[{index}] has unsupported fields: {', '.join(sorted(unknown))}.{extra_hint}")
        source = shot.get("source")
        if not isinstance(source, str) or not source.strip():
            raise ValidationError(f"shots[{index}].source must be a non-empty relative path.")
        rel = Path(source)
        if rel.is_absolute() or ".." in rel.parts:
            raise ValidationError(f"shots[{index}].source must stay inside unedited/{project}/.")
        candidate = (source_root / rel).resolve(strict=False)
        if not candidate.is_relative_to(source_root.resolve()) or not candidate.is_file():
            raise ValidationError(f"shots[{index}].source is missing or escapes the project source folder: {source}")
        normalized_shots.append({"source": rel.as_posix(), "resolved_source": str(candidate)})
    return {"schema_version": 1, "sequence_name": name.strip(), "shots": normalized_shots}


def plan_summary(ws: Workspace, project: str, plan: dict[str, Any] | Path | str) -> dict[str, Any]:
    normalized = load_assembly_plan(ws, project, plan)
    shots: list[dict[str, Any]] = []
    total = 0.0
    for index, shot in enumerate(normalized["shots"]):
        info = probe_media(Path(shot["resolved_source"]))
        duration = info.get("duration_s")
        if duration is None or duration <= 0 or not info.get("video"):
            raise ValidationError(f"Shot {index + 1} is not a usable video with a positive duration.")
        video = info["video"][0]
        shots.append({"source": shot["source"], "resolved_source": shot["resolved_source"], "duration_s": float(duration), "width": video.get("width"), "height": video.get("height")})
        total += float(duration)
    return {"success": True, "dry_run": True, "project": project, "sequence_name": normalized["sequence_name"], "shots": shots, "total_duration_s": round(total, 6), "route": "import_media -> create_sequence_from_clips -> get_sequence_structure readback -> save_project", "notes": ["Verified append-only route uses each source clip's full duration; no trims, effects or titles are automated here."]}


def _close(a: Any, b: Any, tolerance: float) -> bool:
    try:
        return abs(float(a) - float(b)) <= tolerance
    except (TypeError, ValueError):
        return False


def assemble_in_premiere(ws: Workspace, project: str, plan: dict[str, Any] | Path | str, *, bridge: PremiereBridge, expected_project: Path | str, save: bool = True) -> dict[str, Any]:
    expected = Path(expected_project).expanduser().resolve(strict=False)
    status = bridge.verify_connection()
    opened = (status.get("project") or {}).get("path")
    if not opened:
        raise BridgeError("Refusing to edit: no project is open in the connected Premiere instance.")
    actual = Path(opened).expanduser().resolve(strict=False)
    if actual != expected:
        raise BridgeError(f"Refusing to edit the wrong Premiere project: open is '{actual}', expected staging project is '{expected}'.")
    summary = plan_summary(ws, project, plan)
    shots = summary["shots"]
    imported: dict[str, str] = {}
    for shot in shots:
        source = shot["resolved_source"]
        if source in imported:
            continue
        payload = bridge.invoke("import_media", {"filePath": source})
        ident = payload.get("id")
        if not ident:
            raise BridgeError(f"Premiere did not return a project item id for {Path(source).name}.")
        imported[source] = str(ident)
    clip_ids = [imported[shot["resolved_source"]] for shot in shots]
    created = bridge.invoke("create_sequence_from_clips", {"clipIds": clip_ids, "name": summary["sequence_name"]})
    created_data = created.get("data") if isinstance(created.get("data"), dict) else created
    sequence_id = created_data.get("sequenceId") if isinstance(created_data, dict) else None
    if not sequence_id:
        raise BridgeError(f"Premiere did not confirm sequence creation: {created}")
    structure_payload = bridge.invoke("get_sequence_structure", {"sequenceId": sequence_id})
    readback = structure_payload.get("data") if isinstance(structure_payload.get("data"), dict) else structure_payload
    tracks = readback.get("videoTracks") if isinstance(readback, dict) else None
    track0 = next((track for track in (tracks or []) if track.get("index") == 0), None)
    clips = (track0 or {}).get("clips") or []
    total_expected = summary["total_duration_s"]
    tolerance = max(0.08, min(0.25, total_expected * 0.02))
    problems: list[str] = []
    if len(clips) != len(shots):
        problems.append(f"expected {len(shots)} timeline clips on Video 1 but read {len(clips)}")
    cursor = 0.0
    for index, (expected_shot, clip) in enumerate(zip(shots, clips)):
        expected_name = Path(expected_shot["source"]).name
        clip_name = Path(str(clip.get("name", ""))).name
        if clip_name != expected_name:
            problems.append(f"clip {index + 1} name is '{clip_name}', expected '{expected_name}'")
        if not _close(clip.get("start"), cursor, tolerance):
            problems.append(f"clip {index + 1} starts at {clip.get('start')}s, expected {cursor:.3f}s")
        if not _close(clip.get("end"), cursor + expected_shot["duration_s"], tolerance):
            problems.append(f"clip {index + 1} ends at {clip.get('end')}s, expected {cursor + expected_shot['duration_s']:.3f}s")
        if not _close(clip.get("duration"), expected_shot["duration_s"], tolerance):
            problems.append(f"clip {index + 1} duration is {clip.get('duration')}s, expected {expected_shot['duration_s']:.3f}s")
        cursor += expected_shot["duration_s"]
    if not _close(readback.get("durationSeconds"), total_expected, max(tolerance, 0.1)):
        problems.append(f"sequence duration is {readback.get('durationSeconds')}s, expected {total_expected:.3f}s")
    first_dims = (shots[0].get("width"), shots[0].get("height"))
    if first_dims[0] and first_dims[1] and readback.get("width") and readback.get("height") and (readback.get("width"), readback.get("height")) != first_dims:
        problems.append(f"sequence dimensions {readback.get('width')}x{readback.get('height')} differ from first shot {first_dims[0]}x{first_dims[1]}")
    if problems:
        raise BridgeError("Premiere timeline readback did not match the assembly plan; project was not saved: " + "; ".join(problems))
    saved = False
    if save:
        bridge.invoke("save_project", {})
        saved = True
    result: dict[str, Any] = {
        "success": True, "generated_at": utc_now(), "project": project, "premiere_project": str(expected),
        "saved": saved, "readback_verified": True,
        "sequence": {"id": sequence_id, "name": readback.get("name", summary["sequence_name"]), "duration_s": float(readback.get("durationSeconds")), "width": readback.get("width"), "height": readback.get("height")},
        "shots": [{"index": i + 1, "source": shot["source"], "name": Path(shot["source"]).name, "project_item_id": imported[shot["resolved_source"]], "duration_s": shot["duration_s"]} for i, shot in enumerate(shots)],
        "route": summary["route"], "bridge": {"name": (getattr(bridge, "server_info", {}) or {}).get("name"), "version": (getattr(bridge, "server_info", {}) or {}).get("version")},
        "readback": readback,
    }
    state = ws.ensure_state(project); receipt = state / "versions" / "assembly.json"; atomic_write_json(receipt, result); result["receipt_path"] = str(receipt)
    return result
