from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "premiere-editorial-studio"


class SkillContractTests(unittest.TestCase):
    def test_agents_md_is_compact_and_routes_through_skill(self) -> None:
        path = ROOT / "AGENTS.md"
        self.assertTrue(path.is_file(), "AGENTS.md missing")
        text = path.read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 180)
        for required in ["unedited/<project>/", "finished/<project>/", "autonomous_then_review", "skills/premiere-editorial-studio/SKILL.md", "Premiere Pro 2026", "verified", "lessons"]:
            self.assertIn(required, text)
        self.assertIn("## For contributors", text)

    def test_skill_frontmatter_and_progressive_disclosure_files_exist(self) -> None:
        path = SKILL_DIR / "SKILL.md"
        self.assertTrue(path.is_file(), "SKILL.md missing")
        text = path.read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 500)
        match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        self.assertIsNotNone(match, "YAML frontmatter missing")
        front = match.group(1)
        name = re.search(r"^name:\s*(.+)$", front, re.M).group(1).strip()
        desc = re.search(r"^description:\s*(.+)$", front, re.M).group(1).strip()
        self.assertEqual(name, "premiere-editorial-studio")
        self.assertTrue(desc.startswith("Use when "), desc[:80])
        self.assertLessEqual(len(desc), 1024)
        self.assertRegex(name, r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
        for ref in ["references/editorial-playbook.md", "references/runtime.md", "references/review-workflow.md", "references/learning.md", "profiles/warm-creator-ad.json", "profiles/cinematic-landscape.json"]:
            self.assertIn(ref, text, f"SKILL.md must route to {ref}")
            self.assertTrue((SKILL_DIR / ref).is_file(), ref)
        for required in ["autonomous_then_review", "studio doctor", "studio inspect", "studio analyze", "studio review serve", "references/review-workflow.md", "references/learning.md"]:
            self.assertIn(required, text)

    def test_reference_docs_cover_the_approved_core_without_third_party_copy(self) -> None:
        playbook = (SKILL_DIR / "references" / "editorial-playbook.md").read_text(encoding="utf-8")
        runtime = (SKILL_DIR / "references" / "runtime.md").read_text(encoding="utf-8")
        review = (SKILL_DIR / "references" / "review-workflow.md").read_text(encoding="utf-8")
        learning = (SKILL_DIR / "references" / "learning.md").read_text(encoding="utf-8")
        for term in ["hook", "rhythm", "sound", "typography", "3D", "vertical", "cinematic landscape"]:
            self.assertIn(term.lower(), playbook.lower())
        for term in ["ffmpeg", "premiere", "telemetry", "computer use"]:
            self.assertIn(term.lower(), runtime.lower())
        for term in ["review serve", "--open", "review reply", "review resolve", "outdated", "127.0.0.1"]:
            self.assertIn(term.lower(), review.lower())
        for term in ["append_lesson", "lesson add", "scope", "AGENTS.md", "candidate", "rejected"]:
            self.assertIn(term.lower(), learning.lower())

    def test_publication_files_exist_and_profiles_are_valid_json(self) -> None:
        for name in ["README.md", "LICENSE", "CONTRIBUTING.md", "SECURITY.md", "pyproject.toml"]:
            self.assertTrue((ROOT / name).is_file(), name)
        license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("Apache License", license_text)
        self.assertIn("Version 2.0", license_text)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("review-room.png", readme)
        self.assertTrue((ROOT / "docs" / "assets" / "review-room.png").is_file())
        self.assertIn("Review Room", readme)
        for name in ["warm-creator-ad", "cinematic-landscape"]:
            data = json.loads((SKILL_DIR / "profiles" / f"{name}.json").read_text(encoding="utf-8"))
            self.assertEqual(data["id"], name)
            self.assertEqual(len(data["format"]["resolution"]), 2)
        combined = "\n".join((ROOT / n).read_text(encoding="utf-8") for n in ["README.md", "AGENTS.md", "SECURITY.md", "CONTRIBUTING.md"])
        self.assertNotRegex(combined, r"\b(TBD|FIXME|TODO)\b")

    def test_no_private_or_secret_material_is_tracked(self) -> None:
        candidates = [ROOT / "README.md", ROOT / "AGENTS.md", ROOT / "SECURITY.md", SKILL_DIR / "SKILL.md"]
        for path in candidates:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("/Users/prince", text)
            self.assertNotRegex(text, r"ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}")


if __name__ == "__main__":
    unittest.main()