from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.bridge import BridgeError, PremiereBridge  # noqa: E402
from studio.runtime import runtime_status  # noqa: E402

FAKE = [sys.executable, str(ROOT / "tests" / "fixtures" / "fake_bridge.py")]


class BridgeClientTests(unittest.TestCase):
    def test_initialize_and_structured_tool_result_with_telemetry_forced_off(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            project = str(Path(d) / "Fake.prproj")
            with PremiereBridge(FAKE, temp_dir=d, env={"PREMIERE_MCP_TELEMETRY": "1", "FAKE_OPEN_PROJECT": project}, request_timeout=5) as bridge:
                self.assertEqual(bridge.server_info["version"], "1.3.0")
                status = bridge.verify_connection()
                self.assertTrue(status["success"])
                self.assertEqual(status["premiere"]["version"], "26.0.0")
                self.assertEqual(status["env"]["PREMIERE_MCP_TELEMETRY"], "0")
                self.assertEqual(status["env"]["DO_NOT_TRACK"], "1")
                self.assertEqual(status["env"]["PREMIERE_MCP_UPDATE_CHECK"], "0")
                self.assertEqual(status["env"]["PREMIERE_TEMP_DIR"], d)
                echoed = bridge.invoke("read_only_probe", {"x": 1})
                self.assertEqual(echoed["echo"], {"x": 1})

    def test_bridge_error_is_explicit_for_failed_invoke_and_missing_executable(self) -> None:
        with PremiereBridge(FAKE, temp_dir="/tmp", request_timeout=5) as bridge:
            with self.assertRaises(BridgeError) as ctx:
                bridge.invoke("not_a_tool", {})
            self.assertIn("unknown fake tool", str(ctx.exception).lower())
        with self.assertRaises(BridgeError) as ctx:
            PremiereBridge(["/definitely/not/a/real/bridge-binary"], temp_dir="/tmp").start()
        self.assertIn("could not start", str(ctx.exception).lower())

    def test_missing_environment_configuration_and_timeout_are_explicit(self) -> None:
        saved = os.environ.pop("STUDIO_BRIDGE_CLI", None)
        try:
            with self.assertRaises(BridgeError) as ctx:
                PremiereBridge.from_environment()
            self.assertIn("STUDIO_BRIDGE_CLI", str(ctx.exception))
        finally:
            if saved is not None: os.environ["STUDIO_BRIDGE_CLI"] = saved
        bridge = PremiereBridge(FAKE, temp_dir="/tmp", request_timeout=0.3)
        bridge.start()
        try:
            with self.assertRaises(BridgeError) as ctx:
                bridge.call_tool("hang", {})
            self.assertIn("timed out", str(ctx.exception).lower())
        finally:
            bridge.close()

    def test_runtime_status_does_not_claim_assembly_until_bridge_configured_and_verified(self) -> None:
        report = runtime_status(apps_dir=Path("/nonexistent-apps"))
        self.assertFalse(report["capabilities"]["premiere_timeline_editing"]["verified"])
        self.assertIn("premiere_assembly", report["capabilities"])


if __name__ == "__main__":
    unittest.main()
