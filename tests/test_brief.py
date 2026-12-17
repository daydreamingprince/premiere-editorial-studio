from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.brief import default_brief, load_brief, load_profile, save_brief  # noqa: E402
from studio.workspace import Workspace  # noqa: E402


class BriefTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Workspace(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_default_brief_keeps_unknowns_explicit_and_default_mode_is_autonomous_then_review(self) -> None:
        b = default_brief("rooftop-vlog")
        self.assertEqual(b["project"], "rooftop-vlog")
        self.assertEqual(b["autonomy_mode"], "autonomous_then_review")
        for key in ["goal", "audience", "target_duration_s", "style_profile"]:
            self.assertIsNone(b[key])
        self.assertEqual(b["platforms"], [])
        self.assertEqual(b["assumptions"], [])
        self.assertEqual(b["human_review_status"], "not_reviewed")
        self.assertIn("unknown", b["rights"]["music"])
        self.assertEqual(b["schema_version"], 1)

    def test_brief_roundtrip_and_profile_loading_for_both_lanes(self) -> None:
        b = default_brief("launch")
        b.update(goal="Launch the product to existing customers", style_profile="warm-creator-ad", platforms=["instagram"], assumptions=["Assume 30 second vertical cut until feedback says otherwise."], human_review_status="awaiting_human_review")
        path = save_brief(self.ws, "launch", b)
        loaded = load_brief(self.ws, "launch")
        self.assertEqual(loaded["goal"], b["goal"])
        self.assertEqual(loaded["assumptions"], b["assumptions"])
        self.assertTrue(path.is_file())
        vertical = load_profile("warm-creator-ad")
        landscape = load_profile("cinematic-landscape")
        self.assertEqual(vertical["format"]["aspect_ratio"], "9:16")
        self.assertEqual(landscape["format"]["aspect_ratio"], "16:9")
        self.assertEqual(tuple(vertical["format"]["resolution"]), (1080, 1920))
        self.assertEqual(tuple(landscape["format"]["resolution"]), (3840, 2160))
        for profile in (vertical, landscape):
            for key in ["id", "version", "status", "narrative", "pace", "typography", "color", "sound", "motion", "avoid", "provenance"]:
                self.assertIn(key, profile)
            json.dumps(profile)

    def test_save_brief_rejects_bad_mode_and_unknown_profile(self) -> None:
        b = default_brief("launch")
        b["autonomy_mode"] = "yolo"
        with self.assertRaises(ValueError):
            save_brief(self.ws, "launch", b)
        b = default_brief("launch")
        b["style_profile"] = "../escape"
        with self.assertRaises(ValueError):
            save_brief(self.ws, "launch", b)

    def test_load_brief_missing_returns_value_error(self) -> None:
        with self.assertRaises(ValueError):
            load_brief(self.ws, "never-created")

    def test_save_brief_requires_project_match(self) -> None:
        b = default_brief("other")
        with self.assertRaises(ValueError):
            save_brief(self.ws, "launch", b)


if __name__ == "__main__":
    unittest.main()
