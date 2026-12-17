from __future__ import annotations
import contextlib, io, json, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))
from studio.cli import main  # noqa: E402
from studio.forge import forge_available  # noqa: E402
from studio.util import sha256_file  # noqa: E402
from tests.support import have_ffmpeg  # noqa: E402


@unittest.skipUnless(have_ffmpeg() and forge_available(), "ffmpeg + Pillow required")
class CliForgeTests(unittest.TestCase):
    def test_forge_writes_alpha_overlay_and_generated_plan_hint_inside_project_state(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve(); spec = {"schema_version": 1, "name": "Hook Title", "width": 180, "height": 320, "fps": 10, "duration_s": 0.3, "elements": [{"type": "text", "text": "READY", "font": "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "font_size": 28, "color": "#f4b860ff", "x": 0.5, "y": 0.4, "anchor": "mm", "fade_in_s": 0.08}]}
            spec_path = root / "title.json"; spec_path.write_text(json.dumps(spec), encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err): code = main(["--root", str(root), "forge", "demo", "--spec", str(spec_path), "--json"])
            self.assertEqual(code, 0, err.getvalue()); manifest = json.loads(out.getvalue())
            overlay = root / ".studio" / "projects" / "demo" / "work" / "overlays" / "hook-title" / "overlay.mov"
            self.assertTrue(overlay.is_file()); self.assertEqual(manifest["sha256"], sha256_file(overlay))
            hint = manifest["premiere"]["suggested_plan_shot"]
            self.assertEqual(hint["source"], "work/overlays/hook-title/overlay.mov"); self.assertEqual(hint["origin"], "generated"); self.assertEqual(hint["track"], 1); self.assertFalse(hint["link_audio"])
            saved = json.loads((overlay.parent / "manifest.json").read_text(encoding="utf-8")); self.assertEqual(saved["premiere"]["suggested_plan_shot"]["source"], hint["source"])
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err): code = main(["--root", str(root), "forge", "demo", "--spec", str(spec_path)])
            self.assertEqual(code, 0, err.getvalue()); self.assertIn("overlay.mov", out.getvalue())


if __name__ == "__main__":
    unittest.main()
