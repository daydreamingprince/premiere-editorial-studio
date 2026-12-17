from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.cli import main  # noqa: E402
from studio.review import ReviewStore  # noqa: E402
from studio.server import create_server  # noqa: E402
from studio.workspace import Workspace  # noqa: E402
from tests.support import have_ffmpeg, make_video  # noqa: E402


@unittest.skipUnless(have_ffmpeg(), "ffmpeg/ffprobe required")
class EndToEndReviewLoopTests(unittest.TestCase):
    def test_real_export_loop_from_anchored_user_notes_to_resolved_revision(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            ws = Workspace(root)
            project = "e2e-demo"
            source = make_video(root / "export-v1.mp4", duration=1.2, fps=10, width=160, height=90, with_audio=True)
            manifest = {
                "title": "E2E cut", "duration": 1.2, "fps": 10, "width": 160, "height": 90,
                "cuts": [{"id": "cut_01", "label": "Open", "start": 0.0, "end": 0.6}, {"id": "cut_02", "label": "Close", "start": 0.6, "end": 1.2}],
                "effects": [{"id": "fx_title", "label": "Opening title", "kind": "title", "start": 0.1, "end": 0.45, "target_id": "cut_01"}],
            }
            manifest_path = root / "manifest-v1.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = main(["--root", str(root), "review", "publish", project, "--version", "1", "--video", str(source), "--manifest", str(manifest_path), "--json"])
            self.assertEqual(code, 0)
            server, url = create_server(ws, project, port=0)
            thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
            thread.start()
            try:
                def post(path: str, payload: dict) -> dict:
                    req = urllib.request.Request(url + path, data=json.dumps(payload).encode(), method="POST", headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(req, timeout=5) as resp:
                        return json.loads(resp.read())
                cut_note = post("/api/comments", {"version": 1, "body": "Start the open on the action.", "anchor": {"kind": "cut", "target_id": "cut_01"}})["comment"]
                fx_note = post("/api/comments", {"version": 1, "body": "Hold the opening title six frames longer.", "anchor": {"kind": "effect", "target_id": "fx_title"}})["comment"]
                self.assertEqual(cut_note["anchor"]["end"], 0.6)
                self.assertEqual(fx_note["anchor"]["label"], "Opening title")
                with urllib.request.urlopen(url + "/api/state", timeout=5) as resp:
                    state = json.loads(resp.read())
                self.assertEqual(len(state["comments"]), 2)
                self.assertTrue(all(not c["outdated"] for c in state["comments"]))
            finally:
                server.shutdown(); server.server_close(); thread.join(timeout=3)
            store = ReviewStore(ws, project)
            # The editor reads the persisted notes, makes v2 with longer title timing, replies and resolves.
            manifest2 = dict(manifest)
            manifest2["title"] = "E2E cut — v2"
            manifest2["effects"] = [{"id": "fx_title", "label": "Opening title", "kind": "title", "start": 0.1, "end": 0.75, "target_id": "cut_01"}]
            manifest2_path = root / "manifest-v2.json"
            manifest2_path.write_text(json.dumps(manifest2), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--root", str(root), "review", "publish", project, "--version", "2", "--video", str(source), "--manifest", str(manifest2_path)]), 0)
            self.assertEqual(store.current_version(), 2)
            outdated = store.list_comments()
            self.assertEqual(len(outdated), 2)
            self.assertTrue(all(c["outdated"] and c["version"] == 1 for c in outdated))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--root", str(root), "review", "reply", project, "--id", fx_note["id"], "--text", "Title now holds 0.1–0.75 s in v2."]), 0)
                self.assertEqual(main(["--root", str(root), "review", "resolve", project, "--id", fx_note["id"], "--note", "Title duration extended in v2."]), 0)
            comments = store.list_comments()
            thread_rows = [c for c in comments if c["id"] == fx_note["id"] or c.get("parent_id") == fx_note["id"]]
            self.assertEqual(len(thread_rows), 2)
            reply = next(c for c in thread_rows if c.get("parent_id") == fx_note["id"])
            self.assertEqual(reply["author"], "editor")
            resolved = next(c for c in thread_rows if c["id"] == fx_note["id"])
            self.assertEqual(resolved["status"], "resolved")
            self.assertEqual(resolved["resolution_note"], "Title duration extended in v2.")
            self.assertEqual(resolved["body"], "Hold the opening title six frames longer.")
            open_tops = [c for c in store.list_comments(status="open") if not c.get("parent_id")]
            self.assertEqual(len(open_tops), 1)
            self.assertEqual(open_tops[0]["id"], cut_note["id"])


if __name__ == "__main__":
    unittest.main()