from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.lessons import append_lesson, list_lessons  # noqa: E402
from studio.workspace import Workspace  # noqa: E402


def lesson(**overrides):
    base = {
        "scope": "profile",
        "project": "rooftop-vlog",
        "status": "candidate",
        "observation": "The opening felt stronger when the first line started at the cut.",
        "evidence": ["review comment c_abc on cut_01", "viewer feedback 2026-12-17"],
        "proposal": "For warm-creator-ad, consider starting the hook mid-action.",
        "confidence": "low",
    }
    base.update(overrides)
    return base


class LessonTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Workspace(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_lesson_append_is_append_only_and_requires_evidence(self) -> None:
        path = append_lesson(self.ws, lesson())
        first = path.read_bytes()
        self.assertTrue(first.endswith(b"\n"))
        append_lesson(self.ws, lesson(observation="Second observation about sound."))
        second = path.read_bytes()
        self.assertTrue(second.startswith(first))
        rows = list_lessons(self.ws)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["scope"], "profile")
        self.assertTrue(all(r["id"].startswith("les_") for r in rows))
        self.assertTrue(all(r["created_at"].endswith("Z") for r in rows))
        with self.assertRaises(ValueError):
            append_lesson(self.ws, lesson(evidence=[]))
        with self.assertRaises(ValueError):
            append_lesson(self.ws, lesson(observation="   "))

    def test_rejected_lessons_remain_recorded_and_filterable(self) -> None:
        append_lesson(self.ws, lesson(status="approved"))
        append_lesson(self.ws, lesson(status="rejected", observation="Quiet openings are always bad.", proposal="Ban quiet openings globally."))
        append_lesson(self.ws, lesson(status="candidate", scope="project"))
        all_rows = list_lessons(self.ws)
        self.assertEqual(len(all_rows), 3)
        self.assertEqual([r["status"] for r in all_rows], ["approved", "rejected", "candidate"])
        rejected = list_lessons(self.ws, status="rejected")
        self.assertEqual(len(rejected), 1)
        self.assertIn("Ban quiet openings", rejected[0]["proposal"])
        with self.assertRaises(ValueError):
            list_lessons(self.ws, status="forgotten")
        with self.assertRaises(ValueError):
            append_lesson(self.ws, lesson(scope="global-forever", evidence=["one video"]))

    def test_corrupt_ledger_reports_error_instead_of_silently_skipping(self) -> None:
        path = self.ws.knowledge_dir() / "lessons.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("not json\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            list_lessons(self.ws)


if __name__ == "__main__":
    unittest.main()
