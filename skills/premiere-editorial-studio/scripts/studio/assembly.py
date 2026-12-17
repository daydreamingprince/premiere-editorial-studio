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
ALLOWED_SHOT_KEYS = {1: {"source"}, 2: {"source", "origin", "media_type", "source_in_s", "source_out_s", "timeline_start_s", "track", "link_audio"}}


def _load_plan_dict(plan: dict[str, Any] | Path | str) -> dict[str, Any]:
    if isinstance(plan, (str, Path)):
        path = Path(plan)
        try: data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc: raise ValidationError(f"Could not read assembly plan: {exc}") from exc
    else: data = plan
    if not isinstance(data, dict): raise ValidationError("Assembly plan must be a JSON object.")
    unknown = set(data) - ALLOWED_PLAN_KEYS
    if unknown: raise ValidationError(f"Unknown assembly plan fields: {', '.join(sorted(unknown))}")
    if data.get("schema_version") not in {1, 2}: raise ValidationError("Assembly plan schema_version must be 1 or 2.")
    return data


def _finite_number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValidationError(f"{name} must be a finite number.")
    return float(value)


def load_assembly_plan(ws: Workspace, project: str, plan: dict[str, Any] | Path | str) -> dict[str, Any]:
    data = _load_plan_dict(plan); version = int(data["schema_version"])
    name = data.get("sequence_name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120 or any(ord(ch) < 32 for ch in name):
        raise ValidationError("sequence_name must be non-empty text, up to 120 characters, without control characters.")
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots: raise ValidationError("Assembly plan needs a non-empty 'shots' list.")
    if len(shots) > 250: raise ValidationError("Assembly plan is limited to 250 shots in this version.")
    source_root = (ws.source_dir(project)).resolve(); generated_root = ws.state_dir(project).resolve(strict=False)
    if not source_root.is_dir(): raise ValidationError(f"Input folder 'unedited/{project}/' does not exist.")
    normalized_shots: list[dict[str, Any]] = []
    for index, shot in enumerate(shots):
        if not isinstance(shot, dict): raise ValidationError(f"shots[{index}] must be an object.")
        unknown = set(shot) - ALLOWED_SHOT_KEYS[version]
        if unknown:
            hint = " Use schema_version 2 for source ranges/trim timing/tracks." if version == 1 and any(k in unknown for k in {"source_in_s", "source_out_s", "timeline_start_s", "track", "link_audio"}) else ""
            raise ValidationError(f"shots[{index}] has unsupported fields: {', '.join(sorted(unknown))}.{hint}")
        source = shot.get("source")
        if not isinstance(source, str) or not source.strip(): raise ValidationError(f"shots[{index}].source must be a non-empty relative path.")
        rel = Path(source); origin = shot.get("origin", "source") if version == 2 else "source"
        if origin not in {"source", "generated"}: raise ValidationError(f"shots[{index}].origin must be 'source' or 'generated'.")
        if rel.is_absolute() or ".." in rel.parts: raise ValidationError(f"shots[{index}].source must be a contained relative path.")
        if origin == "generated":
            candidate = (generated_root / rel).resolve(strict=False)
            if not candidate.is_relative_to(generated_root) or not candidate.is_file(): raise ValidationError(f"shots[{index}].source is missing or escapes the project generated-assets folder (.studio/projects/{project}/): {source}")
        else:
            candidate = (source_root / rel).resolve(strict=False)
            if not candidate.is_relative_to(source_root) or not candidate.is_file(): raise ValidationError(f"shots[{index}].source is missing or escapes the project source folder: {source}")
        norm: dict[str, Any] = {"source": rel.as_posix(), "resolved_source": str(candidate), "origin": origin}
        if version == 2:
            media_type = shot.get("media_type", "video")
            if media_type not in {"video", "audio"}: raise ValidationError(f"shots[{index}].media_type must be 'video' or 'audio'.")
            norm["media_type"] = media_type
            for key in ("source_in_s", "source_out_s", "timeline_start_s"):
                if shot.get(key) is not None:
                    value = _finite_number(shot[key], f"shots[{index}].{key}")
                    if value < 0: raise ValidationError(f"shots[{index}].{key} cannot be negative.")
                    norm[key] = value
            if "source_in_s" in norm and "source_out_s" in norm and norm["source_out_s"] <= norm["source_in_s"]:
                raise ValidationError(f"shots[{index}] source_out_s must be greater than source_in_s.")
            if shot.get("track") is not None:
                track = shot["track"]
                if isinstance(track, bool) or not isinstance(track, int) or track < 0 or track > 31: raise ValidationError(f"shots[{index}].track must be an integer from 0 to 31.")
                norm["track"] = track
            if shot.get("link_audio") is not None:
                if not isinstance(shot["link_audio"], bool): raise ValidationError(f"shots[{index}].link_audio must be true or false.")
                if media_type == "audio" and shot["link_audio"]: raise ValidationError(f"shots[{index}].link_audio is not applicable to audio-only placements; track is the destination audio-track index.")
                norm["link_audio"] = shot["link_audio"]
        normalized_shots.append(norm)
    return {"schema_version": version, "sequence_name": name.strip(), "shots": normalized_shots}


def plan_summary(ws: Workspace, project: str, plan: dict[str, Any] | Path | str) -> dict[str, Any]:
    normalized = load_assembly_plan(ws, project, plan)
    version = normalized["schema_version"]; shots: list[dict[str, Any]] = []
    track_end: dict[int, float] = {}; intervals: dict[int, list[tuple[float, float, int]]] = {}; requires_batch = False
    for index, shot in enumerate(normalized["shots"]):
        info = probe_media(Path(shot["resolved_source"])); duration = info.get("duration_s"); media_type = shot.get("media_type", "video")
        if duration is None or duration <= 0: raise ValidationError(f"Shot {index + 1} does not have a positive media duration.")
        duration = float(duration); video = None
        if media_type == "video":
            if not info.get("video"): raise ValidationError(f"Shot {index + 1} is marked video but has no usable video stream.")
            video = info["video"][0]
        elif not info.get("audio") or info.get("video"): raise ValidationError(f"Shot {index + 1} is marked audio and must reference an audio-only asset.")
        if version == 1:
            source_in = 0.0; source_out = duration; track = 0; explicit_start = None; link_audio = True
        else:
            source_in = float(shot.get("source_in_s", 0.0)); source_out = float(shot.get("source_out_s", duration)); track = int(shot.get("track", 0))
            explicit_start = shot.get("timeline_start_s"); link_audio = False if media_type == "audio" else bool(shot.get("link_audio", track == 0))
            if source_in >= duration - 0.001: raise ValidationError(f"shots[{index}].source_in_s is at or beyond the source duration ({duration:.3f}s).")
            if source_out > duration + 0.06: raise ValidationError(f"shots[{index}].source_out_s {source_out}s exceeds source duration {duration:.3f}s.")
            source_out = min(source_out, duration)
            if source_out <= source_in + 0.001: raise ValidationError(f"shots[{index}] leaves no positive source range after clamping to the source duration.")
        clip_duration = round(source_out - source_in, 6); lane = (media_type, track)
        start = explicit_start if explicit_start is not None else track_end.get(lane, 0.0)
        start = round(float(start), 6); end = round(start + clip_duration, 6)
        for other_start, other_end, other_index in intervals.get(lane, []):
            if start < other_end - 0.002 and end > other_start + 0.002:
                raise ValidationError(f"shots[{index}] overlaps shots[{other_index}] on {media_type} track {track}; same-track overwrites are not allowed in a plan.")
        intervals.setdefault(lane, []).append((start, end, index)); track_end[lane] = max(track_end.get(lane, 0.0), end)
        if version == 2 and (media_type == "audio" or shot.get("origin") == "generated" or any(key in shot for key in ("source_in_s", "source_out_s", "timeline_start_s", "track", "link_audio"))):
            requires_batch = True
        shots.append({"index": index + 1, "source": shot["source"], "origin": shot.get("origin", "source"), "media_type": media_type, "resolved_source": shot["resolved_source"], "duration_s": duration, "width": video.get("width") if video else None, "height": video.get("height") if video else None, "source_in_s": round(source_in, 6), "source_out_s": round(source_out, 6), "clip_duration_s": clip_duration, "track": track, "timeline_start_s": start, "timeline_end_s": end, "link_audio": link_audio})
    total = max((shot["timeline_end_s"] for shot in shots), default=0.0)
    route = "import_media -> add_to_timeline_batch (trim/gap/layer placement) -> get_sequence_structure readback -> save_project" if requires_batch else "import_media -> create_sequence_from_clips -> get_sequence_structure readback -> save_project"
    notes = ["Schema 2 supports half-open source ranges [source_in_s, source_out_s), explicit timeline_start_s gaps, video layer tracks and independent audio-only placements (media_type=audio; track indexes audio tracks). Same-track overlaps are rejected."] if requires_batch else ["Verified append-only route uses each source clip's full duration; no trims, effects or titles are automated here."]
    return {"success": True, "dry_run": True, "project": project, "schema_version": version, "sequence_name": normalized["sequence_name"], "shots": shots, "total_duration_s": round(total, 6), "requires_batch_route": requires_batch, "route": route, "notes": notes}


def _close(a: Any, b: Any, tolerance: float) -> bool:
    try: return abs(float(a) - float(b)) <= tolerance
    except (TypeError, ValueError): return False


def _clip_ids_by_track(payload: dict[str, Any], kind: str) -> dict[int, list[dict[str, Any]]]:
    result: dict[int, list[dict[str, Any]]] = {}
    for track in payload.get(f"{kind}Tracks", []) or []:
        result[int(track.get("index", 0))] = list(track.get("clips") or [])
    return result


def _verify_readback(readback: dict[str, Any], summary: dict[str, Any], *, requires_batch: bool, tolerance: float) -> list[str]:
    problems: list[str] = []; shots = summary["shots"]; total_expected = summary["total_duration_s"]
    if not _close(readback.get("durationSeconds"), total_expected, max(tolerance, 0.1)): problems.append(f"sequence duration is {readback.get('durationSeconds')}s, expected {total_expected:.3f}s")
    video_shots = [shot for shot in shots if shot.get("media_type", "video") == "video"]
    if not video_shots: problems.append("plan has no video shots to establish sequence picture")
    dims = (video_shots[0].get("width"), video_shots[0].get("height")) if video_shots else (None, None)
    if dims[0] and dims[1] and readback.get("width") and readback.get("height") and (readback.get("width"), readback.get("height")) != dims: problems.append(f"sequence dimensions {readback.get('width')}x{readback.get('height')} differ from first video shot {dims[0]}x{dims[1]}")
    expected_video: dict[int, list[dict[str, Any]]] = {}
    for shot in video_shots: expected_video.setdefault(shot["track"], []).append(shot)
    for track, expected in sorted(expected_video.items()): expected.sort(key=lambda s: s["timeline_start_s"])
    actual_video = _clip_ids_by_track(readback, "video")
    for track in sorted(set(expected_video) | set(actual_video)):
        actual = sorted(actual_video.get(track, []), key=lambda c: float(c.get("start", 0)))
        expected = expected_video.get(track, [])
        if len(actual) != len(expected): problems.append(f"video track {track}: expected {len(expected)} clip(s), read {len(actual)}"); continue
        for position, (shot, clip) in enumerate(zip(expected, actual), 1):
            label = f"video track {track} clip {position}"; actual_name = Path(str(clip.get("name", ""))).name; expected_name = Path(shot["source"]).name
            if actual_name != expected_name: problems.append(f"{label} is '{actual_name}', expected '{expected_name}'")
            for field, expected_value in [("start", shot["timeline_start_s"]), ("end", shot["timeline_end_s"]), ("duration", shot["clip_duration_s"]), ("inPoint", shot["source_in_s"]), ("outPoint", shot["source_out_s"])]:
                if not _close(clip.get(field), expected_value, tolerance): problems.append(f"{label} {field} is {clip.get(field)}, expected {expected_value:.3f}")
    if requires_batch:
        expected_audio: dict[int, list[dict[str, Any]]] = {}
        for shot in shots:
            if shot.get("media_type", "video") == "audio" or shot["link_audio"]: expected_audio.setdefault(shot["track"], []).append(shot)
        for track in expected_audio: expected_audio[track].sort(key=lambda s: s["timeline_start_s"])
        actual_audio = _clip_ids_by_track(readback, "audio")
        for track in sorted(set(expected_audio) | set(actual_audio)):
            actual = sorted(actual_audio.get(track, []), key=lambda c: float(c.get("start", 0))); expected = expected_audio.get(track, [])
            if len(actual) != len(expected): problems.append(f"audio track {track}: expected {len(expected)} placed clip(s), read {len(actual)}"); continue
            for position, (shot, clip) in enumerate(zip(expected, actual), 1):
                label = f"audio track {track} clip {position}"; actual_name = Path(str(clip.get("name", ""))).name; expected_name = Path(shot["source"]).name
                if actual_name != expected_name: problems.append(f"{label} is '{actual_name}', expected '{expected_name}'")
                for field, expected_value in [("start", shot["timeline_start_s"]), ("end", shot["timeline_end_s"]), ("inPoint", shot["source_in_s"]), ("outPoint", shot["source_out_s"])]:
                    if not _close(clip.get(field), expected_value, tolerance): problems.append(f"{label} {field} is {clip.get(field)}, expected {expected_value:.3f}")
    return problems


def assemble_in_premiere(ws: Workspace, project: str, plan: dict[str, Any] | Path | str, *, bridge: PremiereBridge, expected_project: Path | str, save: bool = True) -> dict[str, Any]:
    expected = Path(expected_project).expanduser().resolve(strict=False); status = bridge.verify_connection(); opened = (status.get("project") or {}).get("path")
    if not opened: raise BridgeError("Refusing to edit: no project is open in the connected Premiere instance.")
    actual = Path(opened).expanduser().resolve(strict=False)
    if actual != expected: raise BridgeError(f"Refusing to edit the wrong Premiere project: open is '{actual}', expected staging project is '{expected}'.")
    summary = plan_summary(ws, project, plan); shots = summary["shots"]
    imported: dict[str, str] = {}
    for shot in shots:
        source = shot["resolved_source"]
        if source in imported: continue
        payload = bridge.invoke("import_media", {"filePath": source}); ident = payload.get("id")
        if not ident: raise BridgeError(f"Premiere did not return a project item id for {Path(source).name}.")
        imported[source] = str(ident)
    if summary["requires_batch_route"]:
        first_video = next(shot for shot in shots if shot.get("media_type", "video") == "video")
        created = bridge.invoke("create_sequence_from_clips", {"clipIds": [imported[first_video["resolved_source"]]], "name": summary["sequence_name"]})
        created_data = created.get("data") if isinstance(created.get("data"), dict) else created; sequence_id = created_data.get("sequenceId") if isinstance(created_data, dict) else None
        if not sequence_id: raise BridgeError(f"Premiere did not confirm scratch sequence creation: {created}")
        tracks_payload = bridge.invoke("list_sequence_tracks", {"sequenceId": sequence_id})
        original_ids: list[str] = []
        for kind in ("video", "audio"):
            for clips in _clip_ids_by_track(tracks_payload, kind).values():
                for clip in clips:
                    if clip.get("id"): original_ids.append(str(clip["id"]))
        for clip_id in original_ids: bridge.invoke("remove_from_timeline", {"clipId": clip_id, "sequenceId": sequence_id})
        cleared = bridge.invoke("list_sequence_tracks", {"sequenceId": sequence_id})
        remaining = sum(len(clips) for kind in ("video", "audio") for clips in _clip_ids_by_track(cleared, kind).values())
        if remaining: raise BridgeError(f"Premiere scratch sequence still contains {remaining} clip(s) after clearing; project was not saved.")
        available_video = len(_clip_ids_by_track(cleared, "video")); available_audio = len(_clip_ids_by_track(cleared, "audio"))
        video_shots = [shot for shot in shots if shot.get("media_type", "video") == "video"]
        required_video = max((shot["track"] + 1 for shot in video_shots), default=1)
        required_audio = max((shot["track"] + 1 for shot in shots if shot.get("media_type", "video") == "audio" or shot["link_audio"]), default=1)
        added_tracks = 0
        for kind, have, needed in (("video", available_video, required_video), ("audio", available_audio, required_audio)):
            for _ in range(max(0, needed - have)):
                bridge.invoke("add_track", {"sequenceId": sequence_id, "trackType": kind, "position": "above"}); added_tracks += 1
        if added_tracks:
            cleared = bridge.invoke("list_sequence_tracks", {"sequenceId": sequence_id})
            if len(_clip_ids_by_track(cleared, "video")) < required_video or len(_clip_ids_by_track(cleared, "audio")) < required_audio: raise BridgeError("Premiere scratch sequence is missing planned video/audio lanes after add_track; project was not saved.")
        batch = [{"projectItemId": imported[shot["resolved_source"]], "trackIndex": shot["track"], "time": shot["timeline_start_s"], "linkAudio": False if shot.get("media_type", "video") == "audio" else shot["link_audio"], "sourceInPoint": shot["source_in_s"], "sourceOutPoint": shot["source_out_s"]} for shot in shots]
        batch_payload = bridge.invoke("add_to_timeline_batch", {"sequenceId": sequence_id, "clips": batch})
        if not batch_payload.get("success") or batch_payload.get("status") not in {None, "success"} or int(batch_payload.get("failed", 0)) != 0 or int(batch_payload.get("placed", len(batch))) != len(batch):
            raise BridgeError(f"Premiere did not place every planned clip; project was not saved: {batch_payload}")
        for item in batch_payload.get("results", []) or []:
            if item.get("success") is False: raise BridgeError(f"Premiere rejected a planned placement; project was not saved: {item}")
    else:
        created = bridge.invoke("create_sequence_from_clips", {"clipIds": [imported[shot["resolved_source"]] for shot in shots], "name": summary["sequence_name"]})
        created_data = created.get("data") if isinstance(created.get("data"), dict) else created; sequence_id = created_data.get("sequenceId") if isinstance(created_data, dict) else None
        if not sequence_id: raise BridgeError(f"Premiere did not confirm sequence creation: {created}")
    structure_payload = bridge.invoke("get_sequence_structure", {"sequenceId": sequence_id})
    readback = structure_payload.get("data") if isinstance(structure_payload.get("data"), dict) else structure_payload
    tolerance = max(0.08, min(0.25, summary["total_duration_s"] * 0.02))
    problems = _verify_readback(readback, summary, requires_batch=summary["requires_batch_route"], tolerance=tolerance)
    if problems: raise BridgeError("Premiere timeline readback did not match the assembly plan; project was not saved: " + "; ".join(problems))
    saved = False
    if save:
        bridge.invoke("save_project", {}); saved = True
    result: dict[str, Any] = {
        "success": True, "generated_at": utc_now(), "project": project, "premiere_project": str(expected), "saved": saved, "readback_verified": True,
        "sequence": {"id": sequence_id, "name": readback.get("name", summary["sequence_name"]), "duration_s": float(readback.get("durationSeconds")), "width": readback.get("width"), "height": readback.get("height")},
        "shots": [{"index": shot["index"], "source": shot["source"], "origin": shot.get("origin", "source"), "media_type": shot.get("media_type", "video"), "name": Path(shot["source"]).name, "project_item_id": imported[shot["resolved_source"]], "duration_s": shot["clip_duration_s"], "source_duration_s": shot["duration_s"], "source_in_s": shot["source_in_s"], "source_out_s": shot["source_out_s"], "track": shot["track"], "timeline_start_s": shot["timeline_start_s"], "timeline_end_s": shot["timeline_end_s"], "link_audio": shot["link_audio"]} for shot in shots],
        "route": summary["route"], "bridge": {"name": (getattr(bridge, "server_info", {}) or {}).get("name"), "version": (getattr(bridge, "server_info", {}) or {}).get("version")}, "readback": readback,
    }
    state = ws.ensure_state(project); receipt = state / "versions" / "assembly.json"; atomic_write_json(receipt, result); result["receipt_path"] = str(receipt)
    return result
