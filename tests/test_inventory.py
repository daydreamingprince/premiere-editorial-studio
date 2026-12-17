from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.inventory import inspect_project  # noqa: E402
from studio.workspace import Workspace  # noqa: E402
from tests.support import have_ffmpeg, make_audio, make_video  # noqa: E402


@unittest.skipUnless(have_ffmpeg(), "ffmpeg/ffprobe required")
class InventoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.ws = Workspace(self.root)
        self.project = "Demo Rooftop"
        src = self.ws.source_dir(self.project)
        make_video(src / "footage" / "a-roll.mp4", duration=1.0)
        make_video(src / "footage" / "duplicate.mp4", duration=1.0)
        (src / "footage" / "duplicate.mp4").write_bytes((src / "footage" / "a-roll.mp4").read_bytes())
        make_audio(src / "music" / "bed.wav")
        (src / "brand").mkdir()
        (src / "brand" / "logo.png").write_bytes(b"not-a-real-png")
        (src / "brief.md").write_text("Launch film for the new app.\n", encoding="utf-8")
        refs = src / "references"
        refs.mkdir()
        (refs / "inspo.txt").write_text("Reference notes\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_inspect_preserves_source_hashes_and_classifies_media(self) -> None:
        src = self.ws.source_dir(self.project)
        before = {p.relative_to(src).as_posix(): p.read_bytes() for p in src.rglob("*") if p.is_file()}
        result = inspect_project(self.ws, self.project)
        after = {p.relative_to(src).as_posix(): p.read_bytes() for p in src.rglob("*") if p.is_file()}
        self.assertEqual(before, after)
        self.assertEqual(result["project"], self.project)
        by_name = {Path(a["path"]).name: a for a in result["assets"]}
        self.assertEqual(by_name["a-roll.mp4"]["kind"], "video")
        self.assertEqual(len(by_name["a-roll.mp4"]["aliases"]), 1)
        self.assertIn("duplicate.mp4", by_name["a-roll.mp4"]["aliases"][0])
        self.assertEqual(by_name["bed.wav"]["kind"], "audio")
        self.assertEqual(by_name["logo.png"]["kind"], "image")
        self.assertEqual(by_name["brief.md"]["kind"], "doc")
        self.assertEqual(by_name["inspo.txt"]["kind"], "reference")
        self.assertEqual(by_name["a-roll.mp4"]["role"], "footage")
        saved = json.loads((self.ws.state_dir(self.project) / "inventory.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["schema_version"], 1)
        self.assertEqual(saved["assets"][0]["asset_id"], result["assets"][0]["asset_id"])
        self.assertTrue(all(a["asset_id"].startswith("asset_") for a in result["assets"]))
        self.assertTrue((self.ws.state_dir(self.project) / "run.json").is_file())

    def test_inspect_rejects_missing_source_folder(self) -> None:
        with self.assertRaises(ValueError):
            inspect_project(self.ws, "missing-project")

    def test_inspect_skips_symlinks_without_reading_outside(self) -> None:
        src = self.ws.source_dir(self.project)
        outside = self.root / "outside-secret.txt"
        outside.write_text("do not read", encoding="utf-8")
        (src / "linked.txt").symlink_to(outside)
        result = inspect_project(self.ws, self.project)
        self.assertNotIn("linked.txt", [Path(a["path"]).name for a in result["assets"]])
        self.assertEqual(len(result["skipped_symlinks"]), 1)
        self.assertNotIn("do not read", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
