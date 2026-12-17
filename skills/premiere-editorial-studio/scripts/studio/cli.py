from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from . import __version__
from .analysis import analyze_project
from .brief import default_brief, load_brief, load_profile, save_brief
from .errors import StudioError, ValidationError
from .inventory import inspect_project
from .lessons import append_lesson, list_lessons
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
    if args.init:
        if path.is_file():
            brief = load_brief(ws, args.project)
        else:
            brief = default_brief(args.project)
            save_brief(ws, args.project, brief)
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
    if args.set or args.init:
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
        parser.error(f"Unknown command: {args.command}")
    except StudioError as exc:
        print(f"studio: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
