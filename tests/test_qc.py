from __future__ import annotations

import sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.errors import ValidationError  # noqa: E402
from studio.qc import inspect_export  # noqa: E402
from tests.support import have_ffmpeg, make_video  # noqa: E402


@unittest.skipUnless(have_ffmpeg(), "ffmpeg/ffprobe required")
class ExportQcTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name)
        self.video = make_video(self.root / "master.mp4", duration=1.2, fps=10, width=160, height=90, with_audio=True)

    def tearDown(self) -> None: self.tmp.cleanup()

    def test_passing_export_reports_measured_specs_and_checks(self) -> None:
        report = inspect_export(self.video, expected_width=160, expected_height=90, expected_fps=10, expected_duration_s=1.2)
        self.assertTrue(report["passed"], report.get("blockers"))
        self.assertEqual(report["blockers"], [])
        self.assertEqual(report["exit_code"], 0)
        checks = {c["id"]: c for c in report["checks"]}
        for ident in ["playable", "video_stream", "audio_stream", "width", "height", "fps", "duration", "true_peak", "loudness"]:
            self.assertIn(ident, checks)
            self.assertTrue(checks[ident]["ok"], ident)
        self.assertEqual(report["measured"]["width"], 160)
        self.assertEqual(report["measured"]["height"], 90)
        self.assertAlmostEqual(report["measured"]["fps"], 10.0, delta=0.1)
        self.assertAlmostEqual(report["measured"]["duration_s"], 1.2, delta=0.1)
        self.assertIsNotNone(report["loudness"]["integrated_lufs"])
        self.assertLessEqual(report["loudness"]["true_peak_dbfs"], -1.0)
        self.assertIn("file", report)
        self.assertEqual(len(report["file"]["sha256"]), 64)
        self.assertIn("human review", report["notes"][0].lower())

    def test_quiet_mix_fails_requested_loudness_target_but_passes_without_target(self) -> None:
        ungated = inspect_export(self.video)
        self.assertTrue(ungated["passed"])
        self.assertTrue(any("no integrated loudness target" in w.lower() for w in ungated["warnings"]))
        gated = inspect_export(self.video, target_lufs=-14.0, tolerance_lu=2.0)
        self.assertFalse(gated["passed"])
        self.assertIn("loudness_target", [b["id"] for b in gated["blockers"]])
        self.assertTrue(gated["exit_code"] == 1)

    def test_geometry_and_missing_file_fail_explicitly(self) -> None:
        report = inspect_export(self.video, expected_width=1920, expected_height=1080, expected_fps=30)
        self.assertFalse(report["passed"])
        blockers = {b["id"] for b in report["blockers"]}
        self.assertTrue({"width", "height", "fps"}.issubset(blockers))
        with self.assertRaises(ValidationError):
            inspect_export(self.root / "missing.mp4")

    def test_markdown_report_contains_measured_evidence_and_review_boundary(self) -> None:
        from studio.qc import render_qc_markdown
        report = inspect_export(self.video)
        md = render_qc_markdown(report, project="demo")
        self.assertIn("QC Report", md)
        self.assertIn("PASS", md)
        self.assertIn("160×90", md)
        self.assertIn("human review", md.lower())
        self.assertIn("sha-256", md.lower())


if __name__ == "__main__":
    unittest.main()
