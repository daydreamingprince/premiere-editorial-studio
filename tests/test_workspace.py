from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.util import atomic_write_json, sha256_file  # noqa: E402
from studio.workspace import Workspace, doctor, validate_project_name  # noqa: E402


class ProjectNameTests(unittest.TestCase):
    def test_rejects_traversal_and_slash_names(self) -> None:
        for bad in ["", "   ", ".", "..", "../escape", "a/b", "a\\b", "bad\x00name", "a\nname"]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    validate_project_name(bad)

    def test_accepts_human_project_names(self) -> None:
        for good in ["wedding-film", "Café 01", "my_project.v2", "Q1 Launch"]:
            with self.subTest(good=good):
                self.assertEqual(validate_project_name(good), good.strip())


class WorkspaceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.ws = Workspace(self.root)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_paths_stay_inside_workspace(self) -> None:
        for path in [self.ws.source_dir("Demo"), self.ws.state_dir("Demo"), self.ws.finished_dir("Demo")]:
            self.assertTrue(path.resolve().is_relative_to(self.root))
        self.assertEqual(self.ws.source_dir("Demo"), self.root / "unedited" / "Demo")
        self.assertEqual(self.ws.finished_dir("Demo"), self.root / "finished" / "Demo")
        self.assertEqual(self.ws.state_dir("Demo"), self.root / ".studio" / "projects" / "Demo")
        state = self.ws.ensure_state("Demo")
        self.assertTrue(state.is_dir())
        self.assertFalse(self.ws.source_dir("Demo").exists())

    def test_rejects_symlinked_source_escape(self) -> None:
        outside = Path(tempfile.mkdtemp())
        try:
            (self.root / "unedited").mkdir()
            (self.root / "unedited" / "evil").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                self.ws.source_dir("evil")
        finally:
            outside.rmdir()

    def test_atomic_json_replaces_existing_without_temp_leftovers(self) -> None:
        target = self.ws.root / "state" / "x.json"
        atomic_write_json(target, {"v": 1})
        atomic_write_json(target, {"v": 2, "text": "café"})
        self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"v": 2, "text": "café"})
        self.assertEqual(sorted(p.name for p in target.parent.iterdir()), ["x.json"])

    def test_sha256_file_streams_content(self) -> None:
        p = self.root / "sample.bin"
        data = b"abc123" * 10000
        p.write_bytes(data)
        self.assertEqual(sha256_file(p), hashlib.sha256(data).hexdigest())

    def test_doctor_reports_tools_and_premiere_version_without_mutation(self) -> None:
        report = doctor(self.root)
        self.assertIn("python", report)
        self.assertIn("tools", report)
        self.assertIn("premiere", report)
        self.assertIn("platform", report)
        self.assertFalse((self.root / ".studio").exists())
        if (Path("/Applications/Adobe Premiere Pro 2026/Adobe Premiere Pro 2026.app") / "Contents" / "Info.plist").exists():
            self.assertTrue(report["premiere"]["installed"])
            self.assertEqual(report["premiere"]["version"], "26.0.0")
        json.dumps(report)

    def test_doctor_uses_injected_apps_dir(self) -> None:
        fake = self.root / "Apps"
        (fake / "Adobe Premiere Pro 2026" / "Adobe Premiere Pro 2026.app" / "Contents").mkdir(parents=True)
        report = doctor(self.root, apps_dir=fake)
        self.assertFalse(report["premiere"]["installed"])


if __name__ == "__main__":
    unittest.main()
