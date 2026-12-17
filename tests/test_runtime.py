from __future__ import annotations

import json
import plistlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.runtime import runtime_status  # noqa: E402


class RuntimeStatusTests(unittest.TestCase):
    def test_runtime_status_distinguishes_cua_observed_bridge_unavailable_and_no_premiere_claims(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            report = runtime_status(apps_dir=Path(d))
            self.assertEqual(report["schema_version"], 1)
            self.assertFalse(report["premiere"]["installed"])
            self.assertEqual(report["premiere"]["version"], None)
            self.assertFalse(report["computer_use"]["verifiable_from_cli"])
            self.assertEqual(report["computer_use"]["status"], "host_tool_only")
            self.assertFalse(report["bridge"]["configured"])
            self.assertFalse(report["bridge"]["runtime_verified"])
            caps = report["capabilities"]
            self.assertTrue(caps["inspect"]["implemented"])
            self.assertTrue(caps["review_room"]["implemented"])
            self.assertFalse(caps["premiere_timeline_editing"]["verified"])
            self.assertIn("not yet runtime-verified", caps["premiere_timeline_editing"]["reason"].lower())
            json.dumps(report)

    def test_capability_report_is_json_serializable_and_never_lies(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            bundle = root / "Adobe Premiere Pro 2026" / "Adobe Premiere Pro 2026.app" / "Contents"
            bundle.mkdir(parents=True)
            with (bundle / "Info.plist").open("wb") as handle:
                plistlib.dump({"CFBundleShortVersionString": "26.0.0", "CFBundleIdentifier": "com.adobe.PremierePro.26"}, handle)
            bridge = root / "bin" / "premiere-pro-mcp"
            bridge.parent.mkdir(parents=True)
            bridge.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            bridge.chmod(0o755)
            report = runtime_status(apps_dir=root, bridge_cli=bridge)
            self.assertTrue(report["premiere"]["installed"])
            self.assertEqual(report["premiere"]["version"], "26.0.0")
            self.assertTrue(report["bridge"]["configured"])
            self.assertEqual(report["bridge"]["path"], str(bridge))
            self.assertFalse(report["bridge"]["runtime_verified"])
            self.assertFalse(report["capabilities"]["premiere_timeline_editing"]["verified"])
            self.assertIn("presence of a binary is not live verification", " ".join(report["warnings"]).lower())

    def test_runtime_cli_status_returns_json(self) -> None:
        import contextlib, io
        from studio.cli import main
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["--root", str(ROOT), "runtime", "status", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out.getvalue())
        self.assertIn("capabilities", data)


if __name__ == "__main__":
    unittest.main()
