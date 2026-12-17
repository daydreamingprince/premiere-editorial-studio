from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.cli import main  # noqa: E402


class CliTests(unittest.TestCase):
    def invoke(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_doctor_json_is_machine_readable(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            code, out, err = self.invoke(["doctor", "--json"])
            self.assertEqual(code, 0, err)
            data = json.loads(out)
            self.assertIn("tools", data)
            self.assertIn("premiere", data)
            self.assertEqual(err, "")

    def test_unknown_command_returns_nonzero_and_helpful_error(self) -> None:
        code, out, err = self.invoke(["not-a-command"])
        self.assertNotEqual(code, 0)
        self.assertIn("invalid choice", err.lower())

    def test_brief_init_lesson_add_and_list_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            Path(d, "unedited", "demo").mkdir(parents=True)
            code, out, err = self.invoke(["--root", d, "brief", "demo", "--init", "--json"])
            self.assertEqual(code, 0, err)
            brief = json.loads(out)
            self.assertEqual(brief["autonomy_mode"], "autonomous_then_review")
            code, out, err = self.invoke(["--root", d, "brief", "demo", "--set", "goal=Launch the app", "--set", "style_profile=warm-creator-ad", "--json"])
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["goal"], "Launch the app")
            code, out, err = self.invoke(["--root", d, "lesson", "add", "--scope", "project", "--project", "demo", "--observation", "Hook felt stronger mid-action.", "--evidence", "review comment c_1", "--proposal", "Try mid-action openings on this project.", "--json"])
            self.assertEqual(code, 0, err)
            self.assertTrue(json.loads(out)["id"].startswith("les_"))
            code, out, err = self.invoke(["--root", d, "lesson", "list", "--json"])
            self.assertEqual(code, 0, err)
            self.assertEqual(len(json.loads(out)), 1)
            self.assertEqual(json.loads(out)[0]["project"], "demo")

    def test_brief_init_refuses_to_overwrite_existing(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            Path(d, "unedited", "demo").mkdir(parents=True)
            self.assertEqual(self.invoke(["--root", d, "brief", "demo", "--init"])[0], 0)
            self.assertEqual(self.invoke(["--root", d, "brief", "demo", "--init"])[0], 0)
            before = Path(d, ".studio", "projects", "demo", "brief.json").read_text(encoding="utf-8")
            self.assertEqual(self.invoke(["--root", d, "brief", "demo", "--init"])[0], 0)
            self.assertEqual(before, Path(d, ".studio", "projects", "demo", "brief.json").read_text(encoding="utf-8"))

    def test_review_publish_list_reply_resolve_roundtrip(self) -> None:
        from tests.test_review_store import manifest
        from studio.workspace import Workspace
        from studio.review import ReviewStore
        with tempfile.TemporaryDirectory() as d:
            video = Path(d, "v.mp4")
            video.write_bytes(b"review-video-bytes")
            man = Path(d, "manifest.json")
            man.write_text(json.dumps(manifest()), encoding="utf-8")
            args = ["--root", d, "review", "publish", "demo", "--version", "1", "--video", str(video), "--manifest", str(man), "--json"]
            code, out, err = self.invoke(args)
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["version"], 1)
            store = ReviewStore(Workspace(Path(d)), "demo")
            parent = store.add_comment(1, "user", "Tighten the hook.", {"kind": "cut", "target_id": "cut_01"})
            code, out, err = self.invoke(["--root", d, "review", "reply", "demo", "--id", parent["id"], "--text", "Done in the next pass.", "--json"])
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["author"], "editor")
            code, out, err = self.invoke(["--root", d, "review", "comments", "demo", "--open", "--json"])
            self.assertEqual(code, 0, err)
            rows = json.loads(out)
            self.assertTrue(any(r["id"] == parent["id"] for r in rows))
            self.assertEqual(len(rows), 2)
            code, out, err = self.invoke(["--root", d, "review", "resolve", "demo", "--id", parent["id"], "--note", "Retimed hook", "--json"])
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["status"], "resolved")
            self.assertEqual(json.loads(out)["resolution_note"], "Retimed hook")

    def test_version_flag(self) -> None:


        code, out, err = self.invoke(["--version"])
        self.assertEqual(code, 0, err)
        self.assertIn("0.1.0", out)


if __name__ == "__main__":
    unittest.main()
