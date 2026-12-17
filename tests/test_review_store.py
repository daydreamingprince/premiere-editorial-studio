from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.review import ReviewStore  # noqa: E402
from studio.workspace import Workspace  # noqa: E402


def manifest(**overrides):
    data = {
        "title": "Rooftop launch",
        "duration": 10.0,
        "fps": 30.0,
        "width": 1080,
        "height": 1920,
        "cuts": [
            {"id": "cut_01", "label": "Hook", "start": 0.0, "end": 3.2, "source": "Presenter close-up"},
            {"id": "cut_02", "label": "Proof", "start": 3.2, "end": 7.5, "source": "UI demonstration"},
        ],
        "effects": [
            {"id": "fx_title", "label": "Opening title", "kind": "title", "start": 0.2, "end": 1.8, "target_id": "cut_01"},
            {"id": "fx_sfx", "label": "Whoosh on proof cut", "kind": "sound", "start": 3.15, "end": 3.45, "target_id": "cut_02"},
        ],
        "markers": [],
    }
    data.update(overrides)
    return data


class ReviewStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.ws = Workspace(self.root)
        self.project = "rooftop-launch"
        self.video = self.root / "render.mp4"
        self.video.write_bytes(b"fake-review-video-bytes-001" * 20)
        self.store = ReviewStore(self.ws, self.project)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_manifest_rejects_out_of_range_or_inverted_cut(self) -> None:
        bad1 = manifest(cuts=[{"id": "cut_01", "label": "Too long", "start": 0.0, "end": 10.5}])
        with self.assertRaises(ValueError):
            self.store.publish_version(1, self.video, bad1)
        bad2 = manifest(cuts=[{"id": "cut_01", "label": "Inverted", "start": 4.0, "end": 2.0}])
        with self.assertRaises(ValueError):
            self.store.publish_version(1, self.video, bad2)
        bad3 = manifest(effects=[{"id": "fx_bad", "label": "Missing target", "kind": "title", "start": 1.0, "end": 2.0, "target_id": "cut_missing"}])
        with self.assertRaises(ValueError):
            self.store.publish_version(1, self.video, bad3)
        bad4 = manifest(effects=[{"id": "cut_01", "label": "Duplicate id", "kind": "title", "start": 1.0, "end": 2.0}])
        with self.assertRaises(ValueError):
            self.store.publish_version(1, self.video, bad4)
        self.assertIsNone(self.store.current_version())

    def test_publish_copies_video_and_marks_current_version(self) -> None:
        published = self.store.publish_version(1, self.video, manifest())
        self.assertEqual(published["version"], 1)
        self.assertEqual(published["video"], "review.mp4")
        self.assertEqual(published["project"], self.project)
        vdir = self.store.version_dir(1)
        self.assertEqual((vdir / "review.mp4").read_bytes(), self.video.read_bytes())
        self.assertEqual(json.loads((vdir / "manifest.json").read_text(encoding="utf-8"))["title"], "Rooftop launch")
        self.assertEqual(self.store.current_version(), 1)
        run = json.loads((self.ws.state_dir(self.project) / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(run["current_version"], 1)
        self.assertEqual(run["review"]["current_version"], 1)
        with self.assertRaises(ValueError):
            self.store.publish_version(1, self.video, manifest())
        self.store.publish_version(2, self.video, manifest(title="Revision 2"))
        self.assertEqual(self.store.current_version(), 2)
        self.assertEqual(self.store.load_manifest()["title"], "Revision 2")

    def test_add_comment_persists_anchor_and_generates_stable_id(self) -> None:
        self.store.publish_version(1, self.video, manifest())
        c1 = self.store.add_comment(1, "user", "Start the first line on the action instead.", {"kind": "cut", "target_id": "cut_01"})
        self.assertTrue(c1["id"].startswith("c_"))
        self.assertEqual(c1["anchor"]["start"], 0.0)
        self.assertEqual(c1["anchor"]["end"], 3.2)
        self.assertEqual(c1["anchor"]["label"], "Hook")
        self.assertEqual(c1["status"], "open")
        self.assertEqual(c1["version"], 1)
        c2 = self.store.add_comment(1, "user", "Hold this title a few frames longer.", {"kind": "effect", "target_id": "fx_title"})
        self.assertEqual(c2["anchor"]["start"], 0.2)
        self.assertEqual(c2["anchor"]["end"], 1.8)
        self.assertEqual(c2["anchor"]["label"], "Opening title")
        c3 = self.store.add_comment(1, "user", "At this exact beat the music should breathe.", {"kind": "moment", "start": 1.25})
        self.assertEqual(c3["anchor"]["end"], 1.25)
        stored = json.loads(self.store.comments_path.read_text(encoding="utf-8"))
        self.assertEqual(len(stored["comments"]), 3)
        self.assertEqual(stored["comments"][0]["body"], c1["body"])
        self.assertEqual(self.store.get_comment(c1["id"])["anchor"]["target_id"], "cut_01")

    def test_editor_reply_requires_existing_parent_and_resolution_preserves_record(self) -> None:
        self.store.publish_version(1, self.video, manifest())
        with self.assertRaises(ValueError):
            self.store.add_comment(1, "editor", "Thanks!", parent_id="c_missing")
        user = self.store.add_comment(1, "user", "Title is late relative to the word.", {"kind": "effect", "target_id": "fx_title"})
        reply = self.store.add_comment(1, "editor", "Fixed in v2: title now lands 6 frames earlier.", parent_id=user["id"])
        self.assertEqual(reply["parent_id"], user["id"])
        self.assertEqual(reply["anchor"]["target_id"], "fx_title")
        self.assertEqual(reply["author"], "editor")
        with self.assertRaises(ValueError):
            self.store.update_comment(user["id"], body="Agent rewrote the user's words", author="editor")
        with self.assertRaises(ValueError):
            self.store.update_comment(reply["id"], status="resolved", author="editor")
        resolved = self.store.update_comment(user["id"], status="resolved", author="editor", resolution_note="Title retimed in v2.")
        self.assertEqual(resolved["status"], "resolved")
        self.assertEqual(resolved["resolution_note"], "Title retimed in v2.")
        self.assertEqual(resolved["body"], "Title is late relative to the word.")
        self.assertIsNotNone(resolved["resolved_at"])
        self.assertEqual(len(self.store.list_comments()), 2)

    def test_old_version_comments_are_flagged_outdated_not_moved(self) -> None:
        self.store.publish_version(1, self.video, manifest())
        c = self.store.add_comment(1, "user", "Tighten the second half.", {"kind": "moment", "start": 8.0})
        self.store.publish_version(2, self.video, manifest(title="Revision 2"))
        current = self.store.list_comments()
        self.assertEqual(len(current), 1)
        self.assertTrue(current[0]["outdated"])
        self.assertEqual(current[0]["version"], 1)
        self.assertEqual(current[0]["anchor"]["start"], 8.0)
        self.assertEqual(len(self.store.list_comments(version=1)), 1)
        self.assertEqual(self.store.list_comments(version=2), [])
        self.assertEqual(len(self.store.list_comments(include_outdated=False)), 0)
        summary = self.store.summary()
        self.assertEqual(summary["current_version"], 2)
        self.assertEqual(summary["counts"]["outdated"], 1)

    def test_concurrent_adds_produce_unique_comments_and_valid_json(self) -> None:
        self.store.publish_version(1, self.video, manifest())
        def add(i: int):
            return self.store.add_comment(1, "user", f"Concurrent note {i}", {"kind": "moment", "start": 0.1 * i})
        with ThreadPoolExecutor(max_workers=6) as pool:
            rows = list(pool.map(add, range(1, 13)))
        ids = {r["id"] for r in rows}
        self.assertEqual(len(ids), 12)
        data = json.loads(self.store.comments_path.read_text(encoding="utf-8"))
        self.assertEqual(len(data["comments"]), 12)
        self.assertEqual(len(self.store.list_comments()), 12)

    def test_rejects_unknown_author_empty_body_oversize_body(self) -> None:
        self.store.publish_version(1, self.video, manifest())
        for kwargs in [
            {"author": "stranger", "body": "Hello"},
            {"author": "user", "body": "   "},
            {"author": "user", "body": "x" * 4001},
        ]:
            with self.subTest(kwargs=str(kwargs)[:80]):
                with self.assertRaises(ValueError):
                    self.store.add_comment(1, kwargs["author"], kwargs["body"])
        for anchor in [
            {"kind": "moment", "start": -0.1},
            {"kind": "moment", "start": 10.01},
            {"kind": "moment", "start": 3.0, "end": 2.0},
            {"kind": "cut", "target_id": "cut_missing"},
            {"kind": "effect", "target_id": "cut_01"},
            {"kind": "bogus", "start": 1.0},
        ]:
            with self.subTest(anchor=anchor):
                with self.assertRaises(ValueError):
                    self.store.add_comment(1, "user", "Anchor test", anchor)
        self.assertEqual(self.store.list_comments(), [])
        with self.assertRaises(ValueError):
            self.store.update_comment("c_missing", status="resolved")

    def test_load_manifest_missing_version_is_explicit(self) -> None:
        with self.assertRaises(ValueError):
            self.store.load_manifest(99)


if __name__ == "__main__":
    unittest.main()
