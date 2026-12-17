from __future__ import annotations

import contextlib, io, json, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.cli import main  # noqa: E402
from tests.support import have_ffmpeg, make_video  # noqa: E402

FAKE = str(ROOT / "tests" / "fixtures" / "fake_bridge.py")


@unittest.skipUnless(have_ffmpeg(), "ffmpeg/ffprobe required")
class CliAutomationTests(unittest.TestCase):
    def invoke(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err): code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_bridge_status_and_assemble_dry_run_and_live_with_fake_bridge(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve(); src = root / "unedited" / "demo"; (src / "footage").mkdir(parents=True)
            make_video(src / "footage" / "a.mp4", duration=1.2, fps=10, width=160, height=90)
            make_video(src / "footage" / "b.mp4", duration=0.8, fps=10, width=160, height=90)
            plan = root / "plan.json"; plan.write_text(json.dumps({"schema_version": 1, "sequence_name": "CLI Cut", "shots": [{"source": "footage/a.mp4"}, {"source": "footage/b.mp4"}]}), encoding="utf-8")
            project_file = root / "Stage.prproj"; log = root / "calls.jsonl"
            structure = {"success": True, "data": {"name": "CLI Cut", "id": "seq-1", "durationSeconds": 2.0, "width": 160, "height": 90, "videoTracks": [{"index": 0, "clips": [{"name": "a.mp4", "start": 0.0, "end": 1.2, "duration": 1.2, "inPoint": 0.0, "outPoint": 1.2}, {"name": "b.mp4", "start": 1.2, "end": 2.0, "duration": 0.8, "inPoint": 0.0, "outPoint": 0.8}]}]}}
            env = {"FAKE_OPEN_PROJECT": str(project_file), "FAKE_BRIDGE_CALL_LOG": str(log), "FAKE_STRUCTURE_JSON": json.dumps(structure)}
            with mock.patch.dict(os.environ, env, clear=False):
                code, out, err = self.invoke(["--root", str(root), "bridge", "status", "--bridge-cli", FAKE, "--json"])
                self.assertEqual(code, 0, err); data = json.loads(out); self.assertTrue(data["connection"]["success"]); self.assertEqual(data["bridge"]["version"], "1.3.0")
                code, out, err = self.invoke(["--root", str(root), "assemble", "demo", "--plan", str(plan), "--dry-run", "--json"])
                self.assertEqual(code, 0, err); data = json.loads(out); self.assertTrue(data["dry_run"]); self.assertAlmostEqual(data["total_duration_s"], 2.0, delta=0.12)
                self.assertFalse(log.exists())
                code, out, err = self.invoke(["--root", str(root), "assemble", "demo", "--plan", str(plan), "--project-file", str(project_file), "--bridge-cli", FAKE, "--json"])
                self.assertEqual(code, 0, err); data = json.loads(out); self.assertTrue(data["success"]); self.assertTrue(data["saved"]); self.assertTrue(data["readback_verified"]); self.assertEqual(data["sequence"]["id"], "seq-fake-1")
                calls = [json.loads(line)["tool"] for line in log.read_text(encoding="utf-8").splitlines()]
                self.assertEqual(calls, ["import_media", "import_media", "create_sequence_from_clips", "get_sequence_structure", "save_project"])
                code, out, err = self.invoke(["--root", str(root), "assemble", "demo", "--plan", str(plan), "--project-file", str(root / "wrong.prproj"), "--bridge-cli", FAKE, "--json"])
                self.assertNotEqual(code, 0); self.assertIn("refusing to edit", err.lower())

    def test_bridge_unavailable_is_a_clean_cli_error(self) -> None:
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("STUDIO_BRIDGE_CLI", None)
            code, out, err = self.invoke(["--root", d, "bridge", "status", "--json"])
            self.assertEqual(code, 2)
            self.assertIn("studio_bridge_cli", err.lower())


if __name__ == "__main__":
    unittest.main()