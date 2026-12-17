from __future__ import annotations
import contextlib, gzip, io, json, os, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))
from studio.cli import main  # noqa: E402
from tests.support import have_ffmpeg, make_video  # noqa: E402


@unittest.skipUnless(have_ffmpeg(), "ffmpeg/ffprobe required")
class CliDeliveryTests(unittest.TestCase):
    def invoke(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err): code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_qc_and_deliver_from_plan_produce_finished_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve(); src = root / "unedited" / "demo" / "footage"; src.mkdir(parents=True)
            a = make_video(src / "a.mp4", duration=1.2, fps=10, width=160, height=90, color="0x224466")
            b = make_video(src / "b.mp4", duration=0.8, fps=10, width=160, height=90, color="0x664422")
            export = make_video(root / "exports" / "master.mp4", duration=1.2, fps=10, width=160, height=90, with_audio=True, color="0x334455")
            plan = root / "plan.json"; plan.write_text(json.dumps({"schema_version": 1, "sequence_name": "Demo", "shots": [{"source": "footage/a.mp4"}, {"source": "footage/b.mp4"}]}), encoding="utf-8")
            project = root / "Stage.prproj"
            xml = f"<PremiereData><FilePath>{a.resolve()}</FilePath><RelativePath>../unedited/demo/footage/a.mp4</RelativePath><FilePath>{b.resolve()}</FilePath><RelativePath>../unedited/demo/footage/b.mp4</RelativePath></PremiereData>"
            project.write_bytes(gzip.compress(xml.encode(), mtime=0))
            caption = root / "demo.srt"; caption.write_text("1\n00:00:00,000 --> 00:00:01,000\nHello\n", encoding="utf-8")
            code, out, err = self.invoke(["--root", str(root), "qc", str(export), "--expected-width", "160", "--expected-height", "90", "--expected-fps", "10", "--expected-duration", "1.2", "--json"])
            self.assertEqual(code, 0, err); report = json.loads(out); self.assertTrue(report["passed"]); self.assertEqual(report["measured"]["width"], 160)
            args = ["--root", str(root), "deliver", "demo", "--export", str(export), "--project-file", str(project), "--plan", str(plan), "--caption", str(caption), "--target-lufs", str(report["loudness"]["integrated_lufs"]), "--tolerance-lu", "1.0", "--expected-duration", "1.2", "--json"]
            code, out, err = self.invoke(args)
            self.assertEqual(code, 0, err); manifest = json.loads(out); self.assertEqual(manifest["status"], "technically_verified_awaiting_human_review")
            finished = root / "finished" / "demo"
            for rel in ["video/demo_master.mp4", "premiere/demo.prproj", "premiere/media/a.mp4", "premiere/media/b.mp4", "captions/demo.srt", "delivery-manifest.json", "QC-REPORT.md"]:
                self.assertTrue((finished / rel).is_file(), rel)
            xml2 = gzip.decompress((finished / "premiere" / "demo.prproj").read_bytes()).decode()
            self.assertNotIn(str(a.resolve()), xml2); self.assertIn("<RelativePath>media/a.mp4</RelativePath>", xml2)
            code, out, err = self.invoke(["--root", str(root), "deliver", "demo", "--export", str(export), "--project-file", str(project), "--plan", str(plan), "--target-lufs", "-14", "--json"])
            self.assertNotEqual(code, 0); self.assertIn("qc failed", err.lower())
            self.assertEqual(json.loads((finished / "delivery-manifest.json").read_text())["release"], 1)


if __name__ == "__main__":
    unittest.main()
