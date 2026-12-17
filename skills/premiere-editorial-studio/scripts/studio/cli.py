from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .errors import StudioError
from .workspace import doctor


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="studio", description="Premiere Editorial Studio local toolkit")
    parser.add_argument("--version", action="version", version=f"studio {__version__}")
    parser.add_argument("--root", default=".", help="Workspace root (default: current directory)")
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")
    p_doctor = sub.add_parser("doctor", help="Read-only environment and tool report")
    p_doctor.add_argument("--json", action="store_true", dest="as_json")
    return parser


def _print_doctor(report: dict) -> None:
    print("Premiere Editorial Studio — doctor")
    print(f"  Python {report['python']} on {report['platform']}")
    print(f"  Workspace: {report['workspace']}")
    for name, found in report["tools"].items():
        print(f"  {name:<8} {'found: ' + found if found else 'not found'}")
    pr = report["premiere"]
    print(f"  Premiere {'installed' if pr['installed'] else 'not found in Applications'}" + (f" (version {pr['version']})" if pr["installed"] else ""))
    print("  Live Computer Use/bridge capability is verified separately; doctor never touches Premiere.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2
    try:
        if args.command == "doctor":
            report = doctor(Path(args.root))
            if args.as_json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                _print_doctor(report)
            return 0 if report["ok"] else 1
        parser.error(f"Unknown command: {args.command}")
    except StudioError as exc:
        print(f"studio: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
