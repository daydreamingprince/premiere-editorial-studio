from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Sequence

from . import __version__
from .analysis import analyze_project
from .assembly import assemble_in_premiere, load_assembly_plan, plan_summary
from .bridge import BridgeError, PremiereBridge
from .brief import default_brief, load_brief, load_profile, save_brief
from .captions import build_caption_cues, cues_to_overlay_spec, to_srt, to_vtt
from .delivery import package_delivery
from .errors import CapabilityError, StudioError, ValidationError
from .forge import render_overlay, validate_overlay_spec
from .inventory import inspect_project
from .lessons import append_lesson, list_lessons
from .qc import inspect_export
from .review import ReviewStore
from .runtime import runtime_status
from .transcribe import transcribe_project
from .server import create_server
from .util import atomic_write_json, atomic_write_text, slugify
from .workspace import Workspace, doctor


def _add_json_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true", dest="as_json")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="studio", description="Premiere Editorial Studio local toolkit")
    parser.add_argument("--version", action="version", version=f"studio {__version__}")
    parser.add_argument("--root", default=".", help="Workspace root (default: current directory)")
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")
    p_doctor = sub.add_parser("doctor", help="Read-only environment and tool report")
    _add_json_flag(p_doctor)
    p_inspect = sub.add_parser("inspect", help="Inventory and fingerprint an unedited project")
    p_inspect.add_argument("project")
    _add_json_flag(p_inspect)
    p_analyze = sub.add_parser("analyze", help="Extract local evidence: meters, contacts, scene candidates")
    p_analyze.add_argument("project")
    _add_json_flag(p_analyze)
    p_brief = sub.add_parser("brief", help="Create, update or show the project brief")
    p_brief.add_argument("project")
    p_brief.add_argument("--init", action="store_true", help="Create a default brief if none exists (never overwrites)")
    p_brief.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="Set a brief field; VALUE may be JSON or plain text")
    _add_json_flag(p_brief)
    p_lesson = sub.add_parser("lesson", help="Append-only project/profile/studio learning ledger")
    lesson_sub = p_lesson.add_subparsers(dest="lesson_command", required=True, metavar="action")
    p_add = lesson_sub.add_parser("add", help="Record a candidate or decided lesson with evidence")
    p_add.add_argument("--scope", required=True, choices=["project", "profile", "studio"])
    p_add.add_argument("--project", default=None)
    p_add.add_argument("--status", default="candidate", choices=["candidate", "approved", "rejected", "superseded"])
    p_add.add_argument("--observation", required=True)
    p_add.add_argument("--evidence", action="append", required=True, help="Evidence reference; repeat for multiple")
    p_add.add_argument("--proposal", required=True)
    p_add.add_argument("--confidence", default="low")
    _add_json_flag(p_add)
    p_list = lesson_sub.add_parser("list", help="List lessons, optionally by status")
    p_list.add_argument("--status", default=None)
    _add_json_flag(p_list)
    p_review = sub.add_parser("review", help="Local anchored review workbench and versioned feedback")
    review_sub = p_review.add_subparsers(dest="review_command", required=True, metavar="action")
    p_publish = review_sub.add_parser("publish", help="Publish a review video and timeline manifest as a new version")
    p_publish.add_argument("project")
    p_publish.add_argument("--version", type=int, required=True)
    p_publish.add_argument("--video", required=True, type=Path)
    p_publish.add_argument("--manifest", required=True, type=Path)
    _add_json_flag(p_publish)
    p_serve = review_sub.add_parser("serve", help="Serve a local, loopback-only review room")
    p_serve.add_argument("project")
    p_serve.add_argument("--version", type=int, default=None)
    p_serve.add_argument("--port", type=int, default=8765)
    p_serve.add_argument("--host", default="127.0.0.1")
    p_comments = review_sub.add_parser("comments", help="Read anchored comments for the next editing pass")
    p_comments.add_argument("project")
    p_comments.add_argument("--version", type=int, default=None)
    p_comments.add_argument("--open", action="store_true", help="Only status=open")
    p_comments.add_argument("--json", action="store_true", dest="as_json")
    p_reply = review_sub.add_parser("reply", help="Post an editor reply under a user thread")
    p_reply.add_argument("project")
    p_reply.add_argument("--id", required=True, dest="comment_id")
    p_reply.add_argument("--text", required=True)
    _add_json_flag(p_reply)
    p_resolve = review_sub.add_parser("resolve", help="Resolve a user thread with a note")
    p_resolve.add_argument("project")
    p_resolve.add_argument("--id", required=True, dest="comment_id")
    p_resolve.add_argument("--note", default=None)
    p_resolve.add_argument("--wontfix", action="store_true")
    _add_json_flag(p_resolve)
    p_runtime = sub.add_parser("runtime", help="Truthful capability/runtime status (never mutates Premiere)")
    runtime_sub = p_runtime.add_subparsers(dest="runtime_command", required=True, metavar="action")
    p_runtime_status = runtime_sub.add_parser("status", help="Show local Premiere install and verified capability boundary")
    _add_json_flag(p_runtime_status)
    p_bridge = sub.add_parser("bridge", help="Optional approved Premiere bridge operations")
    bridge_sub = p_bridge.add_subparsers(dest="bridge_command", required=True, metavar="action")
    p_bridge_status = bridge_sub.add_parser("status", help="Connect read-only and report bridge/Premiere/project state")
    p_bridge_status.add_argument("--bridge-cli", default=None, help="Path to pinned bridge executable (or set STUDIO_BRIDGE_CLI)")
    p_bridge_status.add_argument("--temp-dir", default=None)
    _add_json_flag(p_bridge_status)
    p_assemble = sub.add_parser("assemble", help="Assemble ordered full-length shots into an open, expected staging project")
    p_assemble.add_argument("project")
    p_assemble.add_argument("--plan", required=True, type=Path, help="Assembly plan JSON")
    p_assemble.add_argument("--project-file", default=None, type=Path, help="Exact path of the already-open staging .prproj")
    p_assemble.add_argument("--bridge-cli", default=None)
    p_assemble.add_argument("--temp-dir", default=None)
    p_assemble.add_argument("--dry-run", action="store_true", help="Validate/probe plan offline without touching Premiere")
    p_assemble.add_argument("--no-save", action="store_true", help="Do not save project after verified readback")
    p_assemble.add_argument("--sequence-preset", type=Path, default=None, help="Optional installed Premiere .sqpreset to create an explicit format (e.g. vertical) instead of seeding from the first clip")
    _add_json_flag(p_assemble)
    p_qc = sub.add_parser("qc", help="Measure an actual export: streams, geometry, cadence, peak/loudness, lenses")
    p_qc.add_argument("video", type=Path)
    p_qc.add_argument("--expected-width", type=int, default=None)
    p_qc.add_argument("--expected-height", type=int, default=None)
    p_qc.add_argument("--expected-fps", type=float, default=None)
    p_qc.add_argument("--expected-duration", type=float, default=None, dest="expected_duration_s")
    p_qc.add_argument("--target-lufs", type=float, default=None)
    p_qc.add_argument("--tolerance-lu", type=float, default=2.0)
    p_qc.add_argument("--max-true-peak", type=float, default=-1.0)
    _add_json_flag(p_qc)
    p_deliver = sub.add_parser("deliver", help="QC and atomically package a self-contained finished/<project>/ delivery")
    p_deliver.add_argument("project")
    p_deliver.add_argument("--export", required=True, type=Path, help="Actual final render exported from Premiere")
    p_deliver.add_argument("--project-file", required=True, type=Path, help="Final/staging Premiere .prproj")
    p_deliver.add_argument("--plan", type=Path, default=None, help="Assembly plan whose source shots should be bundled as referenced media")
    p_deliver.add_argument("--media", action="append", type=Path, default=[], help="Additional referenced media file; repeat as needed")
    p_deliver.add_argument("--caption", action="append", type=Path, default=[], help="Caption sidecar to include; repeat as needed")
    p_deliver.add_argument("--expected-width", type=int, default=None)
    p_deliver.add_argument("--expected-height", type=int, default=None)
    p_deliver.add_argument("--expected-fps", type=float, default=None)
    p_deliver.add_argument("--expected-duration", type=float, default=None, dest="expected_duration_s")
    p_deliver.add_argument("--target-lufs", type=float, default=None)
    p_deliver.add_argument("--tolerance-lu", type=float, default=2.0)
    p_deliver.add_argument("--max-true-peak", type=float, default=-1.0)
    _add_json_flag(p_deliver)
    p_forge = sub.add_parser("forge", help="Render a deterministic alpha ProRes overlay for captions/title cards (needs Pillow extra)")
    p_forge.add_argument("project")
    p_forge.add_argument("--spec", required=True, type=Path, help="Overlay JSON spec")
    _add_json_flag(p_forge)
    p_transcribe = sub.add_parser("transcribe", help="Optional local ASR into evidence/transcript.json (requires approved faster-whisper extra)")
    p_transcribe.add_argument("project")
    p_transcribe.add_argument("--audio", required=True, help="Audio/video path relative to unedited/<project>/ or project state for generated audio")
    p_transcribe.add_argument("--origin", choices=["source", "generated"], default="source")
    p_transcribe.add_argument("--model", default="base", help="Local faster-whisper model name (weights may download on first use)")
    p_transcribe.add_argument("--language", default=None)
    p_transcribe.add_argument("--device", default="cpu"); p_transcribe.add_argument("--compute-type", default="int8")
    _add_json_flag(p_transcribe)
    p_caption = sub.add_parser("caption", help="Compile timed words to grouped caption cues, SRT/VTT and optional forged alpha overlay")
    p_caption.add_argument("project")
    p_caption.add_argument("--from", dest="from_file", required=True, type=Path, help="Transcript JSON with words[{word,start_s,end_s}] or raw words list")
    p_caption.add_argument("--font", required=True, help="Licensed local font file for caption styling")
    p_caption.add_argument("--font-size", type=int, default=27); p_caption.add_argument("--color", default="#f4eadbff"); p_caption.add_argument("--background", default="#0c0b0ad9"); p_caption.add_argument("--no-background", action="store_true")
    p_caption.add_argument("--width", type=int, default=1080); p_caption.add_argument("--height", type=int, default=1920); p_caption.add_argument("--fps", type=float, default=30.0)
    p_caption.add_argument("--capitalize-cues", action="store_true", help="Sentence-case each compiled caption line for standalone readability"); p_caption.add_argument("--max-words", type=int, default=3); p_caption.add_argument("--max-chars", type=int, default=24); p_caption.add_argument("--pause-gap", type=float, default=0.30); p_caption.add_argument("--min-duration", type=float, default=0.45)
    p_caption.add_argument("--bottom-margin-px", type=float, default=120.0); p_caption.add_argument("--max-width-px", type=float, default=None); p_caption.add_argument("--render", action="store_true", help="Also forge ProRes alpha overlay from compiled cues (needs Pillow)")
    _add_json_flag(p_caption)
    return parser


def _print_doctor(report: dict) -> None:
    print("Premiere Editorial Studio — doctor")
    print(f"  Python {report['python']} on {report['platform']}")
    print(f"  Workspace: {report['workspace']}")
    for name, found in report["tools"].items():
        print(f"  {name:<8} {'found: ' + found if found else 'not found'}")
    pr = report["premiere"]
    label = f"installed (version {pr['version']})" if pr["installed"] else "not found in Applications"
    print(f"  Premiere {label}")
    print("  Live Computer Use/bridge capability is verified separately; doctor never touches Premiere.")


def _print_inventory(data: dict) -> None:
    print(f"Inventory — {data['project']}")
    for asset in data["assets"]:
        probe = asset.get("probe") or {}
        detail = ""
        if probe.get("video"):
            v = probe["video"][0]
            detail = f" · {v.get('width')}×{v.get('height')} {v.get('fps')}fps"
        if probe.get("duration_s") is not None:
            detail += f" · {probe['duration_s']:.2f}s"
        alias = f" (+{len(asset['aliases'])} duplicate path)" if asset.get("aliases") else ""
        print(f"  {asset['kind']:<9} {asset['path']}{detail}{alias}")
    print(f"  {data['counts']['unique_assets']} unique assets · sources untouched")


def _print_analysis(data: dict) -> None:
    print(f"Evidence — {data['project']}")
    print(f"  Video assets: {len(data['video_asset_ids'])}")
    for asset_id, asset in data["assets"].items():
        bits = []
        if asset.get("contact_sheet"):
            bits.append("contact sheet")
        if asset.get("loudness") and asset["loudness"].get("integrated_lufs") is not None:
            bits.append(f"{asset['loudness']['integrated_lufs']} LUFS")
        if asset.get("scene_candidates_s"):
            bits.append(f"{len(asset['scene_candidates_s'])} scene candidate(s)")
        if asset.get("silences"):
            bits.append(f"{len(asset['silences'])} pause span(s)")
        print(f"  {asset_id}: {', '.join(bits) if bits else 'probe-only'}")
    for warning in data.get("warnings", []):
        print(f"  note: {warning}")


def _parse_value(raw: str) -> Any:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def _run_brief(ws: Workspace, args: argparse.Namespace) -> int:
    path = ws.state_dir(args.project) / "brief.json"
    should_write = bool(args.set)
    if args.init:
        if path.is_file():
            brief = load_brief(ws, args.project)
        else:
            brief = default_brief(args.project)
            should_write = True
    else:
        if path.is_file():
            brief = load_brief(ws, args.project)
        elif args.set:
            brief = default_brief(args.project)
        else:
            brief = load_brief(ws, args.project)
    for assignment in args.set:
        if "=" not in assignment:
            raise ValidationError("Use --set key=value.")
        key, value = assignment.split("=", 1)
        key = key.strip().replace("-", "_")
        if key not in brief or key in {"project", "schema_version", "created_at", "updated_at"}:
            raise ValidationError(f"Brief field '{key}' cannot be set by this command.")
        brief[key] = _parse_value(value)
    if should_write:
        save_brief(ws, args.project, brief)
        brief = load_brief(ws, args.project)
    if args.as_json:
        print(json.dumps(brief, ensure_ascii=False, indent=2))
    else:
        print(f"Brief — {brief['project']}  [{brief['autonomy_mode']}]")
        for key in ["goal", "audience", "style_profile", "platforms", "target_duration_s", "caption_language", "human_review_status"]:
            print(f"  {key}: {brief.get(key)}")
        for key in ["assumptions", "must_keep", "never_do"]:
            if brief.get(key):
                print(f"  {key}:")
                for item in brief[key]:
                    print(f"    - {item}")
    return 0


def _run_lesson(ws: Workspace, args: argparse.Namespace) -> int:
    if args.lesson_command == "add":
        path = append_lesson(ws, {"scope": args.scope, "project": args.project, "status": args.status, "observation": args.observation, "evidence": args.evidence, "proposal": args.proposal, "confidence": args.confidence})
        rows = list_lessons(ws)
        row = rows[-1]
        if args.as_json:
            print(json.dumps(row, ensure_ascii=False, indent=2))
        else:
            print(f"Recorded {row['id']} [{row['status']}/{row['scope']}] in {path}")
        return 0
    rows = list_lessons(ws, status=args.status)
    if args.as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        for row in rows:
            print(f"{row['id']}  {row['status']:<9} {row['scope']:<7} {row['observation'][:90]}")
        if not rows:
            print("No lessons recorded yet.")
    return 0


def _print_comments(rows: list[dict]) -> None:
    if not rows:
        print("No comments match.")
        return
    for row in rows:
        anchor = row.get("anchor", {})
        kind = anchor.get("kind", "general")
        label = anchor.get("label") or anchor.get("target_id") or ""
        span = f"{anchor.get('start', 0):.2f}s"
        if anchor.get("end") is not None and anchor.get("end") != anchor.get("start"):
            span += f"–{anchor['end']:.2f}s"
        prefix = "  ↳ " if row.get("parent_id") else ""
        flags = f" [{row['status']}]" if row.get("parent_id") is None else ""
        outdated = " (from an older version)" if row.get("outdated") else ""
        print(f"{prefix}{row['id']} · {row['author']} · v{row['version']} · {kind} {label} @ {span}{flags}{outdated}")
        print(f"      {row['body']}")
        if row.get("resolution_note"):
            print(f"      Resolution: {row['resolution_note']}")


def _run_review(ws: Workspace, args: argparse.Namespace) -> int:
    store = ReviewStore(ws, args.project)
    if args.review_command == "publish":
        try:
            manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValidationError(f"Could not read review manifest: {exc}") from exc
        published = store.publish_version(args.version, args.video, manifest)
        if args.as_json:
            print(json.dumps(published, ensure_ascii=False, indent=2))
        else:
            print(f"Published review v{args.version:03d} for '{args.project}' ({len(published['cuts'])} cuts, {len(published['effects'])} effects).")
        return 0
    if args.review_command == "serve":
        server, url = create_server(ws, args.project, host=args.host, port=args.port, version=args.version)
        print(f"Review preview ready: {url}", flush=True)
        print("Local only. Press Ctrl-C to stop.", flush=True)
        try:
            server.serve_forever(poll_interval=0.25)
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0
    if args.review_command == "comments":
        rows = store.list_comments(version=args.version, status="open" if args.open else None, include_outdated=True)
        if args.as_json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
        else:
            _print_comments(rows)
        return 0
    if args.review_command == "reply":
        parent = store.get_comment(args.comment_id)
        reply = store.add_comment(int(parent["version"]), "editor", args.text, parent_id=args.comment_id)
        print(json.dumps(reply, ensure_ascii=False, indent=2)) if args.as_json else print(f"Posted editor reply {reply['id']} under {args.comment_id}")
        return 0
    if args.review_command == "resolve":
        row = store.resolve_comment(args.comment_id, note=args.note, status="wontfix" if args.wontfix else "resolved")
        print(json.dumps(row, ensure_ascii=False, indent=2)) if args.as_json else print(f"Marked {args.comment_id} as {row['status']}.")
        return 0
    raise ValidationError("Unknown review action.")


def _bridge_from_args(args: argparse.Namespace, *, timeout: float = 120.0) -> PremiereBridge:
    temp_dir = getattr(args, "temp_dir", None) or os.environ.get("PREMIERE_TEMP_DIR") or "/tmp/premiere-mcp-bridge"
    chosen = getattr(args, "bridge_cli", None) or os.environ.get("STUDIO_BRIDGE_CLI")
    if not chosen:
        raise BridgeError("No bridge configured. Pass --bridge-cli or set STUDIO_BRIDGE_CLI to an approved pinned executable.")
    path = Path(chosen).expanduser()
    if not path.is_file():
        raise BridgeError(f"Bridge executable does not exist: {path}")
    command = [str(path)] if os.access(path, os.X_OK) else ["node", str(path)]
    return PremiereBridge(command, temp_dir=temp_dir, request_timeout=timeout)


def _run_bridge(args: argparse.Namespace) -> int:
    if args.bridge_command == "status":
        with _bridge_from_args(args, timeout=35.0) as bridge:
            connection = bridge.verify_connection(timeout=30.0)
            report = {"schema_version": 1, "bridge": bridge.server_info, "connection": connection, "telemetry_env_forced_off": True}
        if args.as_json:
            print(json.dumps(report, ensure_ascii=True, indent=2))
        else:
            project = connection.get("project") or {}
            print(f"Bridge: {bridge.server_info.get('name')} {bridge.server_info.get('version')}")
            print(f"Premiere: {(connection.get('premiere') or {}).get('version')} · status {connection.get('status')}")
            print(f"Open project: {project.get('name')} ({project.get('path')})")
        return 0
    raise ValidationError("Unknown bridge action.")


def _run_assemble(ws: Workspace, args: argparse.Namespace) -> int:
    if args.dry_run:
        summary = plan_summary(ws, args.project, args.plan)
        if args.as_json:
            print(json.dumps(summary, ensure_ascii=True, indent=2))
        else:
            print(f"Assembly dry run — {summary['sequence_name']} ({summary['project']})")
            for i, shot in enumerate(summary["shots"], 1):
                print(f"  {i:02d} {shot['source']} · {shot['duration_s']:.2f}s · {shot['width']}×{shot['height']}")
            print(f"  Total {summary['total_duration_s']:.2f}s · no Premiere changes made")
        return 0
    if args.project_file is None:
        raise ValidationError("Live assembly needs --project-file pointing to the already-open staging .prproj, or use --dry-run.")
    with _bridge_from_args(args, timeout=120.0) as bridge:
        result = assemble_in_premiere(ws, args.project, args.plan, bridge=bridge, expected_project=args.project_file, save=not args.no_save, sequence_preset=args.sequence_preset)
    if args.as_json:
        print(json.dumps(result, ensure_ascii=True, indent=2))
    else:
        print(f"Assembled and read-back-verified: {result['sequence']['name']} · {result['sequence']['duration_s']:.2f}s · {len(result['shots'])} shots · saved={result['saved']}")
        print(f"Receipt: {result['receipt_path']}")
    return 0


def _print_qc(report: dict) -> None:
    measured = report["measured"]
    print(f"QC {report['status'].upper()} — {report['file']['name']}")
    print(f"  {measured.get('width')}×{measured.get('height')} · {measured.get('fps')} fps · {measured.get('duration_s')} s · {measured.get('video_codec')}/{measured.get('audio_codec')}")
    if report.get("loudness"):
        l = report["loudness"]; print(f"  {l.get('integrated_lufs')} LUFS · true peak {l.get('true_peak_dbfs')} dBFS")
    for c in report["checks"]:
        print(f"  {'PASS' if c['ok'] else ('FAIL' if c['blocking'] else 'WARN')}  {c['id']}: {c['detail']}")
    for warning in report.get("warnings", []): print(f"  note: {warning}")
    print("  Automated technical QC only; human review of sound, performance and taste remains required.")


def _run_qc(args: argparse.Namespace) -> int:
    report = inspect_export(args.video, expected_width=args.expected_width, expected_height=args.expected_height, expected_fps=args.expected_fps, expected_duration_s=args.expected_duration_s, target_lufs=args.target_lufs, tolerance_lu=args.tolerance_lu, max_true_peak_dbfs=args.max_true_peak)
    if args.as_json: print(json.dumps(report, ensure_ascii=True, indent=2))
    else: _print_qc(report)
    return int(report["exit_code"])


def _run_deliver(ws: Workspace, args: argparse.Namespace) -> int:
    media = list(args.media)
    if args.plan is not None:
        normalized = load_assembly_plan(ws, args.project, args.plan)
        media.extend(Path(shot["resolved_source"]) for shot in normalized["shots"])
    manifest = package_delivery(ws, args.project, export_path=args.export, project_file=args.project_file, media_files=media, caption_files=args.caption, expected_width=args.expected_width, expected_height=args.expected_height, expected_fps=args.expected_fps, expected_duration_s=args.expected_duration_s, target_lufs=args.target_lufs, tolerance_lu=args.tolerance_lu, max_true_peak_dbfs=args.max_true_peak)
    if args.as_json:
        print(json.dumps(manifest, ensure_ascii=True, indent=2))
    else:
        print(f"Delivered release {manifest['release']} → finished/{args.project}/ ({manifest['status']})")
        print(f"  master: {manifest['files']['video']} · project: {manifest['files']['premiere_project']} · {len(manifest['files']['media'])} media file(s)")
        print("  Automated technical QC passed. Human viewing/listening and creative approval remain pending.")
    return 0


def _run_forge(ws: Workspace, args: argparse.Namespace) -> int:
    try:
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValidationError(f"Could not read overlay spec: {exc}") from exc
    normalized = validate_overlay_spec(spec)
    state = ws.ensure_state(args.project); rel_dir = f"work/overlays/{normalized['slug']}"; out_dir = state / rel_dir; manifest = render_overlay(spec, out_dir)
    overlay_rel = f"{rel_dir}/overlay.mov"; manifest["premiere"]["suggested_plan_shot"]["source"] = overlay_rel
    atomic_write_json(out_dir / "manifest.json", manifest)
    if args.as_json:
        print(json.dumps(manifest, ensure_ascii=True, indent=2))
    else:
        print(f"Forged {manifest['name']} → .studio/projects/{args.project}/{overlay_rel}")
        print(f"  {manifest['width']}×{manifest['height']} · {manifest['fps']} fps · {manifest['frame_count']} frames · ProRes 4444 alpha · {manifest['bytes']} bytes")
    return 0


def _run_transcribe(ws: Workspace, args: argparse.Namespace) -> int:
    evidence = transcribe_project(ws, args.project, args.audio, generated=args.origin == "generated", backend=None, model_name=args.model, language=args.language, device=args.device, compute_type=args.compute_type)
    if args.as_json: print(json.dumps(evidence, ensure_ascii=True, indent=2))
    else: print(f"Transcribed {len(evidence['words'])} word(s), language {evidence['language']} → .studio/projects/{args.project}/evidence/transcript.json")
    return 0


def _run_caption(ws: Workspace, args: argparse.Namespace) -> int:
    try: raw = json.loads(args.from_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc: raise ValidationError(f"Could not read transcript input: {exc}") from exc
    if isinstance(raw, dict): words = raw.get("words"); total = raw.get("duration_s") or None; segments = raw.get("segments")
    elif isinstance(raw, list): words = raw; total = None; segments = None
    else: raise ValidationError("Transcript input must be a words list or an object containing words.")
    cues = build_caption_cues(words, max_words=args.max_words, max_chars=args.max_chars, pause_gap_s=args.pause_gap, min_duration_s=args.min_duration, total_duration_s=total, segments=segments, capitalize=args.capitalize_cues)
    state = ws.ensure_state(args.project); out_dir = state / "work" / "captions"; out_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_text(out_dir / "captions.srt", to_srt(cues)); atomic_write_text(out_dir / "captions.vtt", to_vtt(cues)); atomic_write_json(out_dir / "cues.json", {"schema_version": 1, "project": args.project, "cues": cues})
    result: dict[str, Any] = {"success": True, "project": args.project, "cues": cues, "srt": "work/captions/captions.srt", "vtt": "work/captions/captions.vtt", "cues_json": "work/captions/cues.json"}
    if args.render:
        style: dict[str, Any] = {"font": args.font, "font_size": args.font_size, "color": args.color, "background_radius": 12, "padding_x": 16, "padding_y": 9, "bottom_margin_px": args.bottom_margin_px, "fade_in_s": 0.04, "fade_out_s": 0.04, "scale_from": 0.98, "shadow": True, "shadow_blur": 2, "shadow_offset_y": 2}
        if not args.no_background: style["background"] = args.background
        if args.max_width_px is not None: style["max_width_px"] = args.max_width_px
        spec = cues_to_overlay_spec(cues, name=f"{args.project} — Word Captions", width=args.width, height=args.height, fps=args.fps, style=style)
        overlay_dir = state / "work" / "overlays" / f"{slugify(args.project, 'project')}-word-captions"; manifest = render_overlay(spec, overlay_dir)
        rel_dir = overlay_dir.relative_to(state).as_posix(); manifest["premiere"]["suggested_plan_shot"]["source"] = f"{rel_dir}/overlay.mov"; atomic_write_json(overlay_dir / "manifest.json", manifest); result["overlay"] = manifest; result["overlay_spec"] = spec
    if args.as_json: print(json.dumps(result, ensure_ascii=True, indent=2))
    else:
        print(f"Compiled {len(cues)} caption cue(s) → .studio/projects/{args.project}/work/captions/captions.srt / .vtt")
        if args.render: print(f"Forged alpha captions → .studio/projects/{args.project}/{result['overlay']['premiere']['suggested_plan_shot']['source']}")
        else: print("Add --render (with Pillow) to forge the alpha overlay.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2
    try:
        ws = Workspace(Path(args.root))
        if args.command == "doctor":
            report = doctor(ws.root)
            print(json.dumps(report, ensure_ascii=False, indent=2)) if args.as_json else _print_doctor(report)
            return 0 if report["ok"] else 1
        if args.command == "inspect":
            data: Any = inspect_project(ws, args.project)
            print(json.dumps(data, ensure_ascii=False, indent=2)) if args.as_json else _print_inventory(data)
            return 0
        if args.command == "analyze":
            data = analyze_project(ws, args.project)
            print(json.dumps(data, ensure_ascii=False, indent=2)) if args.as_json else _print_analysis(data)
            return 0
        if args.command == "brief":
            return _run_brief(ws, args)
        if args.command == "lesson":
            return _run_lesson(ws, args)
        if args.command == "review":
            return _run_review(ws, args)
        if args.command == "bridge":
            return _run_bridge(args)
        if args.command == "assemble":
            return _run_assemble(ws, args)
        if args.command == "qc":
            return _run_qc(args)
        if args.command == "deliver":
            return _run_deliver(ws, args)
        if args.command == "forge":
            return _run_forge(ws, args)
        if args.command == "transcribe":
            return _run_transcribe(ws, args)
        if args.command == "caption":
            return _run_caption(ws, args)
        if args.command == "runtime":
            report = runtime_status()
            if args.as_json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                pr = report["premiere"]
                print(f"Premiere: {'installed ' + str(pr['version']) if pr['installed'] else 'not found'}")
                print("Computer Use: host-tool-only (not verifiable by CLI)")
                print("Automatic timeline editing: NOT YET RUNTIME-VERIFIED")
                print("Review Room / inspect / analyze: implemented locally")
                for warning in report["warnings"]:
                    print(f"  warning: {warning}")
            return 0
        parser.error(f"Unknown command: {args.command}")
    except StudioError as exc:
        print(f"studio: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
