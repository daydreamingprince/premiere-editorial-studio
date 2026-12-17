from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from . import __version__
from .analysis import analyze_project
from .errors import StudioError
from .inventory import inspect_project
from .workspace import Workspace, doctor


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="studio", description="Premiere Editorial Studio local toolkit")
    parser.add_argument("--version", action="version", version=f"studio {__version__}")
    parser.add_argument("--root", default=".", help="Workspace root (default: current directory)")
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")
    p_doctor = sub.add_parser("doctor", help="Read-only environment and tool report")
    p_doctor.add_argument("--json", action="store_true", dest="as_json")
    p_inspect = sub.add_parser("inspect", help="Inventory and fingerprint an unedited project")
    p_inspect.add_argument("project")
    p_inspect.add_argument("--json", action="store_true", dest="as_json")
    p_analyze = sub.add_parser("analyze", help="Extract local evidence: meters, contacts, scene candidates")
    p_analyze.add_argument("project")
    p_analyze.add_argument("--json", action="store_true", dest="as_json")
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
        parser.error(f"Unknown command: {args.command}")
    except StudioError as exc:
        print(f"studio: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
