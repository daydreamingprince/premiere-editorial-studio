from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.assembly import assemble_in_premiere, load_assembly_plan, plan_summary  # noqa: E402
from studio.bridge import BridgeError, PremiereBridge  # noqa: E402
from studio.errors import ValidationError  # noqa: E402
from studio.workspace import Workspace  # noqa: E402
from tests.support import have_ffmpeg, make_video  # noqa: E402

FAKE = [sys.executable, str(ROOT / "tests" / "fixtures" / "fake_bridge.py")]


@unittest.skipUnless(have_ffmpeg(), "ffmpeg/ffprobe required")
class AssemblyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name).resolve(); self.ws = Workspace(self.root)
        self.project = "assembly-demo"; src = self.ws.source_dir(self.project)
        self.a = make_video(src / "footage" / "a.mp4", duration=1.2, fps=10, width=160, height=90, with_audio=True)
        self.b = make_video(src / "footage" / "b.mp4", duration=0.8, fps=10, width=160, height=90, with_audio=True)
        self.project_file = self.root / "staging" / "Stage.prproj"
        self.log = self.root / "bridge-calls.jsonl"
        self.plan = {"schema_version": 1, "sequence_name": "Test Assembly", "shots": [{"source": "footage/a.mp4"}, {"source": "footage/b.mp4"}]}
        self.structure = {"success": True, "tool": "get_sequence_structure", "data": {
            "name": "Test Assembly", "id": "seq-fake-1", "durationSeconds": 2.0, "width": 160, "height": 90,
            "videoTracks": [{"index": 0, "name": "Video 1", "clipCount": 2, "clips": [
                {"name": "a.mp4", "start": 0.0, "end": 1.2, "duration": 1.2, "inPoint": 0.0, "outPoint": 1.2},
                {"name": "b.mp4", "start": 1.2, "end": 2.0, "duration": 0.8, "inPoint": 0.0, "outPoint": 0.8},
            ]}], "audioTracks": []}}

    def tearDown(self) -> None: self.tmp.cleanup()

    def bridge_env(self, structure=None, open_project=None) -> dict:
        return {"FAKE_OPEN_PROJECT": str(open_project or self.project_file), "FAKE_BRIDGE_CALL_LOG": str(self.log), "FAKE_STRUCTURE_JSON": json.dumps(structure or self.structure)}

    def calls(self):
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()] if self.log.exists() else []

    def test_plan_validation_and_workspace_containment(self) -> None:
        loaded = load_assembly_plan(self.ws, self.project, self.plan)
        self.assertEqual([s["source"] for s in loaded["shots"]], ["footage/a.mp4", "footage/b.mp4"])
        self.assertTrue(all(Path(s["resolved_source"]).is_file() for s in loaded["shots"]))
        for bad in [
            {"schema_version": 3, "sequence_name": "x", "shots": [{"source": "footage/a.mp4"}]},
            {"schema_version": 1, "sequence_name": "", "shots": [{"source": "footage/a.mp4"}]},
            {"schema_version": 1, "sequence_name": "x", "shots": []},
            {"schema_version": 1, "sequence_name": "x", "shots": [{"source": "../outside.mp4"}]},
            {"schema_version": 1, "sequence_name": "x", "shots": [{"source": str(self.a)}]},
            {"schema_version": 1, "sequence_name": "x", "shots": [{"source": "footage/a.mp4", "source_in_s": 0.1, "source_out_s": 0.5}]},
            {"schema_version": 1, "sequence_name": "x", "shots": [{"source": "missing.mp4"}]},
        ]:
            with self.subTest(bad=str(bad)[:100]):
                with self.assertRaises((ValidationError, ValueError)):
                    load_assembly_plan(self.ws, self.project, bad)

    def test_dry_run_summary_probes_sources_without_touching_bridge_or_state(self) -> None:
        summary = plan_summary(self.ws, self.project, self.plan)
        self.assertEqual(summary["sequence_name"], "Test Assembly")
        self.assertEqual(len(summary["shots"]), 2)
        self.assertAlmostEqual(summary["shots"][0]["duration_s"], 1.2, delta=0.08)
        self.assertAlmostEqual(summary["total_duration_s"], 2.0, delta=0.12)
        self.assertFalse((self.ws.state_dir(self.project)).exists())
        self.assertFalse(self.log.exists())

    def test_guard_mismatch_aborts_before_any_mutation(self) -> None:
        env = self.bridge_env(open_project=self.root / "SomebodyElses.prproj")
        with PremiereBridge(FAKE, temp_dir=self.root, env=env, request_timeout=5) as bridge:
            with self.assertRaises(BridgeError) as ctx:
                assemble_in_premiere(self.ws, self.project, self.plan, bridge=bridge, expected_project=self.project_file)
        self.assertIn("refusing", str(ctx.exception).lower())
        self.assertEqual(self.calls(), [])

    def test_successful_assembly_imports_creates_reads_back_and_saves_after_verification(self) -> None:
        env = self.bridge_env()
        with PremiereBridge(FAKE, temp_dir=self.root, env=env, request_timeout=5) as bridge:
            result = assemble_in_premiere(self.ws, self.project, self.plan, bridge=bridge, expected_project=self.project_file)
        self.assertTrue(result["success"]); self.assertTrue(result["saved"])
        self.assertEqual(result["sequence"]["id"], "seq-fake-1")
        self.assertAlmostEqual(result["sequence"]["duration_s"], 2.0, delta=0.08)
        self.assertTrue(result["readback_verified"])
        self.assertEqual([s["name"] for s in result["shots"]], ["a.mp4", "b.mp4"])
        tools = [c["tool"] for c in self.calls()]
        self.assertEqual(tools[:2], ["import_media", "import_media"])
        self.assertEqual(tools[2], "create_sequence_from_clips")
        self.assertEqual(tools[3], "get_sequence_structure")
        self.assertEqual(tools[4], "save_project")
        receipt = Path(result["receipt_path"])
        self.assertTrue(receipt.is_file())
        saved = json.loads(receipt.read_text(encoding="utf-8"))
        self.assertEqual(saved["sequence"]["id"], "seq-fake-1")

    def test_readback_mismatch_raises_and_never_saves(self) -> None:
        bad = json.loads(json.dumps(self.structure))
        bad["data"]["videoTracks"][0]["clips"][1]["start"] = 4.0
        env = self.bridge_env(structure=bad)
        with PremiereBridge(FAKE, temp_dir=self.root, env=env, request_timeout=5) as bridge:
            with self.assertRaises(BridgeError) as ctx:
                assemble_in_premiere(self.ws, self.project, self.plan, bridge=bridge, expected_project=self.project_file)
        self.assertIn("readback", str(ctx.exception).lower())
        tools = [c["tool"] for c in self.calls()]
        self.assertNotIn("save_project", tools)
        self.assertFalse(list((self.ws.state_dir(self.project) / "versions").glob("*.json")) if (self.ws.state_dir(self.project) / "versions").exists() else [])


if __name__ == "__main__":
    unittest.main()