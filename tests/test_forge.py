from __future__ import annotations
import json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.errors import CapabilityError, ValidationError  # noqa: E402
from studio.forge import forge_available, render_overlay, validate_overlay_spec  # noqa: E402
from studio.media import probe_media  # noqa: E402
from studio.util import sha256_file  # noqa: E402
from tests.support import have_ffmpeg  # noqa: E402

GEORGIA = "/System/Library/Fonts/Supplemental/Georgia Bold Italic.ttf"
ARIAL = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"


@unittest.skipUnless(have_ffmpeg() and forge_available(), "ffmpeg and Pillow forge extra required")
class OverlayForgeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name)
        self.spec = {"schema_version": 1, "name": "Hook Title Overlay", "width": 180, "height": 320, "fps": 10, "duration_s": 0.4,
            "elements": [
                {"type": "text", "text": "HESITANT", "font": GEORGIA, "font_size": 28, "color": "#ffd18a", "x": 0.5, "y": 0.30, "anchor": "mm", "start_s": 0.0, "end_s": 0.4, "fade_in_s": 0.1, "fade_out_s": 0.1, "slide_from_y": 10, "scale_from": 0.92},
                {"type": "rect", "x": 0.5, "y": 0.47, "width": 0.22, "height": 0.025, "radius": 3, "fill": "#f4b860e6", "start_s": 0.05, "end_s": 0.35, "fade_in_s": 0.08, "fade_out_s": 0.08},
            ],
            "cues": [{"text": "I was", "start_s": 0.04, "end_s": 0.21}, {"text": "finally ready", "start_s": 0.21, "end_s": 0.39}],
            "style": {"font": ARIAL, "font_size": 17, "color": "#f4eadb", "background": "#0c0b0acc", "background_radius": 7, "padding_x": 9, "padding_y": 6, "bottom_margin_px": 22, "max_width_px": 140, "fade_in_s": 0.05, "fade_out_s": 0.05},
        }

    def tearDown(self) -> None: self.tmp.cleanup()

    def test_renders_transparent_prores_overlay_poster_and_manifest_with_font_provenance(self) -> None:
        out = self.root / "hook-title"
        manifest = render_overlay(self.spec, out)
        mov = out / "overlay.mov"
        self.assertTrue(mov.is_file()); self.assertGreater(mov.stat().st_size, 1000)
        self.assertTrue((out / "poster.png").is_file()); self.assertTrue((out / "manifest.json").is_file())
        self.assertEqual(manifest["file"], "overlay.mov"); self.assertEqual(manifest["frame_count"], 4); self.assertEqual(manifest["sha256"], sha256_file(mov))
        self.assertEqual(manifest["codec"], "prores_ks"); self.assertEqual(manifest["profile"], "4444"); self.assertEqual(manifest["pix_fmt"], "yuva444p10le")
        info = probe_media(mov); self.assertEqual(info["video"][0]["codec"], "prores"); self.assertEqual(info["video"][0]["width"], 180); self.assertEqual(info["video"][0]["height"], 320); self.assertAlmostEqual(info["duration_s"], 0.4, delta=0.12)
        self.assertTrue(all(len(f["sha256"]) == 64 for f in manifest["fonts"])); self.assertEqual(len(manifest["fonts"]), 2)
        from PIL import Image
        poster = Image.open(out / "poster.png"); self.assertEqual(poster.mode, "RGBA")
        alpha = poster.getchannel("A"); low, high = alpha.getextrema(); self.assertEqual(low, 0); self.assertGreater(high, 150)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mov), "-frames:v", "2", "-pix_fmt", "rgba", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        self.assertEqual(len(raw) % (180 * 320 * 4), 0); self.assertGreater(len(raw), 0)
        alphas = raw[3::4]; self.assertIn(0, alphas); self.assertGreater(max(alphas), 100)
        self.assertIn("overlay.mov", manifest["premiere"]["suggested_plan_shot"]["source"])

    def test_invalid_specs_are_rejected_before_encoding(self) -> None:
        base = json.loads(json.dumps(self.spec))
        cases = []
        for mutate in [lambda s: s.update(schema_version=2), lambda s: s.update(width=0), lambda s: s.update(fps=0), lambda s: s.update(duration_s=-1), lambda s: s["elements"][0].update(font="/missing/font.ttf"), lambda s: s["elements"][0].update(color="red"), lambda s: s["elements"][0].update(text=""), lambda s: s["elements"][0].update(start_s=0.5, end_s=0.2), lambda s: s["elements"][0].update(scale_from=1.5), lambda s: s["elements"][1].update(width=0), lambda s: s.update(unknown=1), lambda s: s["elements"].append({"type": "video", "source": "x"})]:
            s = json.loads(json.dumps(base)); mutate(s); cases.append(s)
        for case in cases:
            with self.subTest(case=str(case)[:100]):
                with self.assertRaises(ValidationError): validate_overlay_spec(case)
        out = self.root / "never"
        with self.assertRaises(ValidationError): render_overlay(cases[3], out)
        self.assertFalse(out.exists())

    def test_safe_area_gate_rejects_clipped_text_and_mispositioned_captions(self) -> None:
        valid = validate_overlay_spec(self.spec); self.assertEqual(valid["safe_margin_px"], 6)
        cases = []
        big = json.loads(json.dumps(self.spec)); big["elements"][0]["font_size"] = 34; cases.append((big, "oversized title"))
        off = json.loads(json.dumps(self.spec)); off["elements"][0]["x"] = 0.02; cases.append((off, "title off left edge"))
        cap = json.loads(json.dumps(self.spec)); cap["cues"][0]["text"] = "extraordinarilylongcaptionword"; cases.append((cap, "unbreakable caption wider than safe frame"))
        neg = json.loads(json.dumps(self.spec)); neg["safe_margin_px"] = -1; cases.append((neg, "negative safe margin"))
        for case,label in cases:
            with self.subTest(label=label):
                with self.assertRaises(ValidationError) as ctx: render_overlay(case, self.root / ("never-" + label.replace(" ", "-")))
                self.assertIn("safe", str(ctx.exception).lower())
        tight = json.loads(json.dumps(self.spec)); tight["safe_margin_px"] = 2
        from PIL import Image
        manifest = render_overlay(tight, self.root / "tight-ok")
        self.assertEqual(manifest["width"], 180); self.assertTrue((self.root / "tight-ok" / "poster.png").is_file())
        self.assertGreater(Image.open(self.root / "tight-ok" / "poster.png").getchannel("A").getextrema()[1], 100)

    def test_missing_pillow_is_an_explicit_capability_error(self) -> None:
        import studio.forge as forge
        with mock.patch.object(forge, "Image", None):
            with self.assertRaises(CapabilityError) as ctx: render_overlay(self.spec, self.root / "x")
        self.assertIn("pillow", str(ctx.exception).lower())


if __name__ == "__main__":
    unittest.main()