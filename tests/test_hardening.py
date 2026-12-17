from __future__ import annotations

import json
import socket
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.inventory import inspect_project  # noqa: E402
from studio.lessons import append_lesson  # noqa: E402
from studio.review import ReviewStore  # noqa: E402
from studio.server import create_server  # noqa: E402
from studio.workspace import Workspace  # noqa: E402
from tests.test_review_store import manifest  # noqa: E402


class WorkspaceContainmentRegressionTests(unittest.TestCase):
    def test_rejects_symlinked_state_base_escape_on_ensure_state_and_knowledge(self) -> None:
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as outside:
            root = Path(d).resolve(); ext = Path(outside).resolve()
            (root / ".studio").mkdir()
            (root / ".studio" / "projects").symlink_to(ext, target_is_directory=True)
            ws = Workspace(root)
            with self.assertRaises(ValueError):
                ws.ensure_state("proj")
            self.assertEqual(list(ext.iterdir()), [])
            (root / ".studio" / "knowledge").symlink_to(ext, target_is_directory=True)
            with self.assertRaises(ValueError):
                append_lesson(ws, {"scope": "project", "observation": "x", "evidence": ["y"], "proposal": "z"})
            self.assertEqual(list(ext.iterdir()), [])

    def test_rejects_symlinked_edited_base_escape_before_reading(self) -> None:
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as outside:
            root = Path(d).resolve(); ext = Path(outside).resolve()
            (ext / "secret.txt").write_text("external data", encoding="utf-8")
            (root / "unedited").symlink_to(ext, target_is_directory=True)
            ws = Workspace(root)
            with self.assertRaises(ValueError):
                inspect_project(ws, "secret.txt")


class ReviewStoreHardeningTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name).resolve()
        self.ws = Workspace(self.root); self.video = self.root / "v.mp4"; self.video.write_bytes(b"video-bytes" * 20)
        self.store = ReviewStore(self.ws, "demo")

    def tearDown(self) -> None: self.tmp.cleanup()

    def test_resolved_thread_replies_are_not_reported_as_open(self) -> None:
        self.store.publish_version(1, self.video, manifest())
        parent = self.store.add_comment(1, "user", "Change this", {"kind": "moment", "start": 1.0})
        reply = self.store.add_comment(1, "editor", "Done", parent_id=parent["id"])
        self.store.update_comment(parent["id"], status="resolved", author="editor")
        open_rows = self.store.list_comments(status="open")
        self.assertEqual(open_rows, [])
        resolved_rows = self.store.list_comments(status="resolved")
        self.assertEqual({r["id"] for r in resolved_rows}, {parent["id"], reply["id"]})

    def test_concurrent_same_version_publish_has_one_clean_winner(self) -> None:
        def publish():
            try:
                return ("ok", self.store.publish_version(1, self.video, manifest())["version"])
            except ValueError as exc:
                return ("validation", str(exc))
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda _: publish(), range(2)))
        self.assertEqual(sorted(o[0] for o in outcomes), ["ok", "validation"])
        self.assertEqual(self.store.current_version(), 1)
        self.assertIn("already exists", [o[1] for o in outcomes if o[0] == "validation"][0].lower())

    def test_out_of_order_publish_does_not_move_run_pointer_backwards(self) -> None:
        self.store.publish_version(2, self.video, manifest(title="v2"))
        self.store.publish_version(1, self.video, manifest(title="v1"))
        run = json.loads((self.ws.state_dir("demo") / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(run["current_version"], 2)
        self.assertIn("v002", run["review"]["manifest"])
        self.assertEqual(self.store.current_version(), 2)

    def test_comment_body_with_unpaired_surrogate_is_rejected(self) -> None:
        self.store.publish_version(1, self.video, manifest())
        with self.assertRaises(ValueError):
            self.store.add_comment(1, "user", "bad \ud800 text")
        self.assertEqual(self.store.list_comments(), [])

    def test_anchor_frame_must_be_integral_consistent_and_in_range(self) -> None:
        self.store.publish_version(1, self.video, manifest())
        for frame in [1.9, 999999, 301, 15]:
            with self.subTest(frame=frame):
                with self.assertRaises(ValueError):
                    self.store.add_comment(1, "user", "frame anchor", {"kind": "moment", "start": 1.0, "frame": frame})
        good = self.store.add_comment(1, "user", "frame anchor", {"kind": "moment", "start": 1.0, "frame": 30})
        self.assertEqual(good["anchor"]["frame"], 30)


class ReviewServerHardeningTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name).resolve(); self.ws = Workspace(self.root)
        self.video = self.root / "v.mp4"; self.video.write_bytes(b"0123456789" * 30)
        self.store = ReviewStore(self.ws, "srv"); self.store.publish_version(1, self.video, manifest())
        self.server, self.url = create_server(self.ws, "srv", port=0)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True); self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown(); self.server.server_close(); self.thread.join(timeout=3); self.tmp.cleanup()

    def get_state(self) -> dict:
        with urllib.request.urlopen(self.url + "/api/state", timeout=5) as r: return json.loads(r.read())

    def test_unpinned_server_follows_latest_version_for_new_requests(self) -> None:
        self.assertEqual(self.get_state()["version"], 1)
        self.store.publish_version(2, self.video, manifest(title="v2"))
        state = self.get_state()
        self.assertEqual(state["version"], 2)
        self.assertEqual(state["current_version"], 2)
        pinned, url2 = create_server(self.ws, "srv", port=0, version=1)
        t2 = threading.Thread(target=pinned.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True); t2.start()
        try:
            with urllib.request.urlopen(url2 + "/api/state", timeout=5) as r: self.assertEqual(json.loads(r.read())["version"], 1)
        finally:
            pinned.shutdown(); pinned.server_close(); t2.join(timeout=3)

    def test_surrogate_comment_returns_4xx_not_broken_connection(self) -> None:
        raw = b'{"version":1,"body":"bad \\ud800 text"}'
        req = urllib.request.Request(self.url + "/api/comments", data=raw, method="POST", headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r: self.fail("expected 4xx"); body = r.read()
        except urllib.error.HTTPError as exc:
            code = exc.code; body = exc.read(); exc.close()
        self.assertEqual(code, 400)
        self.assertEqual(json.loads(body)["ok"], False)
        self.assertTrue(self.get_state()["ok"])

    def test_early_rejection_closes_connection_so_pipelined_next_request_is_not_corrupted(self) -> None:
        host, port = self.server.server_address[:2]
        payload = b"helloGET /api/health HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n"
        request = b"POST /api/comments HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: text/plain\r\nContent-Length: 5\r\n\r\n" + payload
        with socket.create_connection((host, port), timeout=3) as sock:
            sock.sendall(request); sock.settimeout(2); chunks = []
            try:
                while True:
                    chunk = sock.recv(4096)
                    if not chunk: break
                    chunks.append(chunk)
            except socket.timeout: pass
        response = b"".join(chunks)
        self.assertIn(b" 415 ", response.split(b"\r\n", 1)[0])
        self.assertNotIn(b"501", response)
        self.assertNotIn(b"helloGET", response)
        self.assertTrue(self.get_state()["ok"])


class ReviewClientSourceRegressionTests(unittest.TestCase):
    def test_edit_mode_renders_and_headers_follow_version_changes(self) -> None:
        js = (ROOT / "skills" / "premiere-editorial-studio" / "scripts" / "studio" / "web" / "app.js").read_text(encoding="utf-8")
        self.assertNotRegex(js, r"function renderComments\(\)\s*\{\s*if \(S\.editingId\) return;")
        self.assertIn("function updateVersionLabels(", js)
        self.assertIn("updateVersionLabels(data);", js)


if __name__ == "__main__":
    unittest.main()
