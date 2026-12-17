from __future__ import annotations
import contextlib, io, json, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))
from studio.captions import build_caption_cues, cues_to_overlay_spec, to_srt, to_vtt  # noqa: E402
from studio.errors import ValidationError  # noqa: E402
from studio.forge import forge_available  # noqa: E402
from tests.support import have_ffmpeg  # noqa: E402

WORDS = [{"word": "I", "start_s": 0.10, "end_s": 0.20}, {"word": "was", "start_s": 0.20, "end_s": 0.35}, {"word": "hesitant.", "start_s": 0.36, "end_s": 0.80}, {"word": "At", "start_s": 0.90, "end_s": 1.00}, {"word": "first.", "start_s": 1.02, "end_s": 1.40}, {"word": "Yet", "start_s": 1.50, "end_s": 1.60}, {"word": "we", "start_s": 1.60, "end_s": 1.70}, {"word": "kept", "start_s": 1.70, "end_s": 2.00}, {"word": "going", "start_s": 2.00, "end_s": 2.50}]


class CaptionCompilerTests(unittest.TestCase):
    def test_groups_by_word_limit_punctuation_and_pause_gap(self) -> None:
        cues = build_caption_cues(WORDS, max_words=3, max_chars=24, pause_gap_s=0.30)
        self.assertEqual([c["text"] for c in cues], ["I was hesitant.", "At first.", "Yet we kept", "going"])
        self.assertEqual((cues[0]["start_s"], cues[0]["end_s"]), (0.10, 0.80))
        self.assertEqual((cues[1]["start_s"], cues[1]["end_s"]), (0.90, 1.40))
        gapped = [{"word": "Hello", "start_s": 0.0, "end_s": 0.3}, {"word": "world", "start_s": 0.8, "end_s": 1.1}]
        self.assertEqual([c["text"] for c in build_caption_cues(gapped)], ["Hello", "world"])
        wrapped = [{"word": "supercalifragilistic", "start_s": 0.0, "end_s": 0.3}, {"word": "ok", "start_s": 0.31, "end_s": 0.5}]
        self.assertEqual([c["text"] for c in build_caption_cues(wrapped, max_chars=10)], ["supercalifragilistic", "ok"])

    def test_short_cues_extend_for_readability_without_overlapping_next(self) -> None:
        words = [{"word": "Go.", "start_s": 0.1, "end_s": 0.2}, {"word": "Now", "start_s": 0.3, "end_s": 0.4}]
        cues = build_caption_cues(words, max_words=1, min_duration_s=0.45)
        self.assertEqual(cues[0]["end_s"], 0.29); self.assertGreater(cues[0]["end_s"], 0.2); self.assertLess(cues[0]["end_s"], cues[1]["start_s"])
        cues2 = build_caption_cues(words, max_words=1, min_duration_s=0.45, total_duration_s=2.0)
        self.assertEqual(cues2[-1]["end_s"], 0.75)

    def test_phrase_aware_compilation_uses_asr_segments_and_balanced_clauses(self) -> None:
        sentence = "But the mountain never asks you to be ready, it only asks for your first step."
        words = []; t = 11.86
        for token in sentence.split(): words.append({"word": token, "start_s": round(t, 3), "end_s": round(t + 0.18, 3)}); t += 0.2
        cues = build_caption_cues(words, max_words=5, max_chars=40, min_duration_s=0.6, segments=[{"start_s": 11.86, "end_s": round(t, 3), "text": sentence}])
        self.assertEqual([c["text"] for c in cues], ["But the mountain never", "asks you to be ready,", "it only asks", "for your first step."])
        self.assertEqual(cues[0]["start_s"], 11.86); self.assertLess(cues[-1]["start_s"], cues[-1]["end_s"])
        title = build_caption_cues(words, max_words=5, max_chars=40, min_duration_s=0.6, segments=[{"start_s": 11.86, "end_s": round(t, 3), "text": sentence}], capitalize=True)
        self.assertEqual([c["text"] for c in title], ["But the mountain never", "Asks you to be ready,", "It only asks", "For your first step."])
        legacy = build_caption_cues(words, max_words=5, max_chars=40)
        self.assertNotEqual([c["text"] for c in legacy], [c["text"] for c in cues])
        with self.assertRaises(ValidationError): build_caption_cues(words, segments=[{"start_s": 2.0, "end_s": 1.0}])

    def test_invalid_words_are_rejected(self) -> None:
        for words in [[], [{"word": "", "start_s": 0.0, "end_s": 0.1}], [{"word": "x", "start_s": -0.1, "end_s": 0.1}], [{"word": "x", "start_s": 0.5, "end_s": 0.3}], [{"word": "x", "start_s": "bad", "end_s": 0.3}]]:
            with self.subTest(words=words):
                with self.assertRaises(ValidationError): build_caption_cues(words)

    def test_srt_vtt_format_timing_and_arrow_sanitising(self) -> None:
        cues = build_caption_cues(WORDS, max_words=3)
        srt = to_srt(cues); vtt = to_vtt(cues)
        self.assertIn("1\n00:00:00,100 --> 00:00:00,800\nI was hesitant.\n", srt)
        self.assertTrue(srt.endswith("\n")); self.assertEqual(srt.count(" --> "), 4)
        self.assertTrue(vtt.startswith("WEBVTT\n\n")); self.assertIn("00:00:00.100 --> 00:00:00.800\nI was hesitant.\n", vtt)
        evil = [{"text": "a --> b", "start_s": 0.0, "end_s": 1.0}]
        self.assertNotIn("a --> b", to_srt(evil)); self.assertIn("a → b", to_srt(evil))
        with self.assertRaises(ValidationError): to_srt([])

    def test_overlay_spec_uses_compiled_cues_and_enough_duration(self) -> None:
        cues = build_caption_cues(WORDS, max_words=3); style = {"font": "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "font_size": 27}
        spec = cues_to_overlay_spec(cues, name="Speech Demo — Word Captions", width=540, height=960, fps=30, style=style)
        self.assertEqual(spec["schema_version"], 1); self.assertEqual(len(spec["cues"]), 4); self.assertEqual(spec["elements"], [])
        self.assertGreaterEqual(spec["duration_s"], 2.5); self.assertEqual(spec["style"], style)
        with self.assertRaises(ValidationError): cues_to_overlay_spec(cues, name="x", width=540, height=960, fps=30, style=style, duration_s=1.0)


@unittest.skipUnless(have_ffmpeg() and forge_available(), "ffmpeg+Pillow required")
class CliCaptionTests(unittest.TestCase):
    def test_caption_cli_compiles_words_exports_sidecars_and_optionally_forges_overlay(self) -> None:
        from studio.cli import main
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve(); transcript = root / "transcript.json"; transcript.write_text(json.dumps({"words": WORDS}), encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            args = ["--root", str(root), "caption", "speech-demo", "--from", str(transcript), "--font", "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "--font-size", "24", "--width", "540", "--height", "960", "--fps", "30", "--render", "--json"]
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err): code = main(args)
            self.assertEqual(code, 0, err.getvalue()); data = json.loads(out.getvalue())
            state = root / ".studio" / "projects" / "speech-demo"
            self.assertTrue((state / data["srt"]).is_file()); self.assertTrue((state / data["vtt"]).is_file()); self.assertEqual(len(data["cues"]), 4)
            self.assertIn("I was hesitant.", (state / data["srt"]).read_text(encoding="utf-8"))
            self.assertTrue((state / data["overlay"]["premiere"]["suggested_plan_shot"]["source"]).is_file())
            self.assertEqual(data["overlay"]["premiere"]["suggested_plan_shot"]["origin"], "generated")
            out2, err2 = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out2), contextlib.redirect_stderr(err2): code2 = main(["--root", str(root), "caption", "speech-demo", "--from", str(transcript), "--font", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"])
            self.assertEqual(code2, 0, err2.getvalue()); self.assertIn("captions.srt", out2.getvalue()); self.assertIn("Add --render", out2.getvalue())


if __name__ == "__main__":
    unittest.main()
