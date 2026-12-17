from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.analysis import analyze_project  # noqa: E402
from studio.errors import CapabilityError  # noqa: E402
from studio.media import probe_media  # noqa: E402
from studio.transcribe import speech_capability  # noqa: E402
from studio.workspace import Workspace  # noqa: E402
from tests.support import have_ffmpeg, make_audio, make_video  # noqa: E402


@unittest.skipUnless(have_ffmpeg(), "ffmpeg/ffprobe required")
class AnalysisTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.ws = Workspace(self.root)
        self.project = "analysis-demo"
        src = self.ws.source_dir(self.project) / "footage"
        self.video = make_video(src / "clip.mp4", duration=1.6, with_audio=True)
        make_audio(self.ws.source_dir(self.project) / "music" / "tone.wav", duration=1.0)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_probe_returns_duration_resolution_fps_audio(self) -> None:
        info = probe_media(self.video)
        self.assertAlmostEqual(info["duration_s"], 1.6, delta=0.15)
        self.assertEqual(info["video"][0]["width"], 160)
        self.assertEqual(info["video"][0]["height"], 90)
        self.assertAlmostEqual(info["video"][0]["fps"], 10.0, delta=0.1)
        self.assertEqual(info["audio"][0]["sample_rate"], 48000)
        self.assertEqual(info["audio"][0]["channels"], 1)
        json.dumps(info)

    def test_analyze_writes_durable_evidence_and_contact_sheet(self) -> None:
        result = analyze_project(self.ws, self.project)
        state = self.ws.state_dir(self.project)
        evidence_path = state / "evidence" / "analysis.json"
        self.assertTrue(evidence_path.is_file())
        self.assertTrue((state / "inventory.json").is_file())
        asset = result["assets"][result["video_asset_ids"][0]]
        self.assertIsNotNone(asset["loudness"]["integrated_lufs"])
        self.assertIsNotNone(asset["loudness"]["true_peak_dbfs"])
        self.assertIsInstance(asset["scene_candidates_s"], list)
        self.assertIsInstance(asset["silences"], list)
        sheet = state / asset["contact_sheet"]
        self.assertTrue(sheet.is_file())
        self.assertGreater(sheet.stat().st_size, 1000)
        saved = json.loads(evidence_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["schema_version"], 1)
        self.assertIn("asr", saved["capabilities"])
        self.assertEqual(saved["capabilities"]["asr"]["available"], speech_capability()["available"])
        self.assertEqual(asset["analysis_notes"], [])

    def test_analysis_is_rerunnable_and_updates_generated_at(self) -> None:
        first = analyze_project(self.ws, self.project)
        second = analyze_project(self.ws, self.project)
        self.assertEqual(first["video_asset_ids"], second["video_asset_ids"])
        self.assertGreaterEqual(second["generated_at"], first["generated_at"])

    def test_missing_ffprobe_is_explicit_error(self) -> None:
        with mock.patch("studio.media.shutil.which", return_value=None):
            with self.assertRaises(CapabilityError) as ctx:
                probe_media(self.video)
        self.assertIn("ffprobe", str(ctx.exception))

    def test_probe_rejects_non_media_file(self) -> None:
        fake = self.root / "not-media.mp4"
        fake.write_text("nope", encoding="utf-8")
        with self.assertRaises(ValueError):
            probe_media(fake)


if __name__ == "__main__":
    unittest.main()