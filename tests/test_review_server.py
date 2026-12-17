from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "premiere-editorial-studio" / "scripts"))

from studio.review import ReviewStore  # noqa: E402
from studio.server import create_server  # noqa: E402
from studio.workspace import Workspace  # noqa: E402
from tests.test_review_store import manifest  # noqa: E402


class ReviewServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.ws = Workspace(self.root)
        self.project = "server-demo"
        self.video_bytes = bytes(range(256)) * 10
        src = self.root / "render.mp4"
        src.write_bytes(self.video_bytes)
        self.store = ReviewStore(self.ws, self.project)
        self.store.publish_version(1, src, manifest(title="Review Demo"))
        self.server, self.url = create_server(self.ws, self.project, port=0, version=1)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self.tmp.cleanup()

    def request(self, method: str, path: str, *, data=None, headers=None, raw: bool = False):
        body = data
        req_headers = dict(headers or {})
        if isinstance(data, (dict, list)):
            body = json.dumps(data).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/json")
        elif isinstance(data, str):
            body = data.encode("utf-8")
        req = urllib.request.Request(self.url + path, data=body, method=method, headers=req_headers)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                payload = resp.read()
                if raw:
                    return resp.status, dict(resp.headers), payload
                return resp.status, json.loads(payload) if payload else None
        except urllib.error.HTTPError as exc:
            payload = exc.read()
            exc.close()
            if raw:
                return exc.code, dict(exc.headers), payload
            try:
                return exc.code, json.loads(payload)
            except json.JSONDecodeError:
                return exc.code, payload.decode("utf-8", "replace")

    def test_state_returns_manifest_and_comments(self) -> None:
        code, state = self.request("GET", "/api/state")
        self.assertEqual(code, 200)
        self.assertTrue(state["ok"])
        self.assertEqual(state["version"], 1)
        self.assertEqual(state["current_version"], 1)
        self.assertEqual(state["versions"], [1])
        self.assertEqual(state["manifest"]["title"], "Review Demo")
        self.assertEqual(state["manifest"]["video_url"], "/media/v001/review.mp4")
        self.assertEqual(len(state["manifest"]["cuts"]), 2)
        self.assertEqual(state["comments"], [])
        code, health = self.request("GET", "/api/health")
        self.assertEqual(code, 200)
        self.assertTrue(health["ok"])
        code, err = self.request("GET", "/api/state?version=99")
        self.assertEqual(code, 404)
        self.assertFalse(err["ok"])

    def test_post_comment_roundtrip_and_patch_resolve(self) -> None:
        code, created = self.request("POST", "/api/comments", data={"version": 1, "body": "Start the first line on the action.", "anchor": {"kind": "cut", "target_id": "cut_01"}})
        self.assertEqual(code, 201)
        comment = created["comment"]
        self.assertEqual(comment["author"], "user")
        self.assertEqual(comment["anchor"]["label"], "Hook")
        code, state = self.request("GET", "/api/state")
        self.assertEqual(len(state["comments"]), 1)
        self.assertEqual(state["comments"][0]["body"], "Start the first line on the action.")
        code, patched = self.request("PATCH", f"/api/comments/{comment['id']}", data={"status": "resolved", "resolution_note": "Done in v2"})
        self.assertEqual(code, 200)
        self.assertEqual(patched["comment"]["status"], "resolved")
        self.assertEqual(patched["comment"]["resolution_note"], "Done in v2")
        code, _ = self.request("PATCH", "/api/comments/c_missing", data={"status": "resolved"})
        self.assertEqual(code, 404)
        code, reply = self.request("POST", "/api/comments", data={"version": 1, "body": "Editor says fixed", "parent_id": comment["id"], "author": "editor"})
        self.assertEqual(code, 201)
        self.assertEqual(comment_from(reply)["author"], "user")

    def test_rejects_non_json_wrong_origin_or_oversized_body_with_4xx(self) -> None:
        code, _ = self.request("POST", "/api/comments", data="hello", headers={"Content-Type": "text/plain"})
        self.assertEqual(code, 415)
        code, _ = self.request("POST", "/api/comments", data={"version": 1, "body": "hi"}, headers={"Origin": "https://evil.example"})
        self.assertEqual(code, 403)
        huge = json.dumps({"version": 1, "body": "x" * 25000})
        code, _ = self.request("POST", "/api/comments", data=huge, headers={"Content-Type": "application/json"})
        self.assertEqual(code, 413)
        code, _ = self.request("POST", "/api/comments", data="{not json", headers={"Content-Type": "application/json"})
        self.assertEqual(code, 400)
        code, _ = self.request("POST", "/api/comments", data={"version": 1, "body": "   "})
        self.assertEqual(code, 400)
        code, _ = self.request("PATCH", "/api/comments/c_whatever", data={"body": "x"}, headers={"Origin": "https://evil.example"})
        self.assertEqual(code, 403)
        self.assertEqual(self.store.list_comments(), [])

    def test_range_request_returns_206_correct_bytes(self) -> None:
        code, headers, payload = self.request("GET", "/media/v001/review.mp4", headers={"Range": "bytes=10-19"}, raw=True)
        self.assertEqual(code, 206)
        self.assertEqual(payload, self.video_bytes[10:20])
        self.assertEqual(headers["Content-Range"], f"bytes 10-19/{len(self.video_bytes)}")
        self.assertEqual(headers["Accept-Ranges"], "bytes")
        code, headers, payload = self.request("GET", "/media/v001/review.mp4", headers={"Range": "bytes=-16"}, raw=True)
        self.assertEqual(code, 206)
        self.assertEqual(payload, self.video_bytes[-16:])
        code, headers, payload = self.request("GET", "/media/v001/review.mp4", raw=True)
        self.assertEqual(code, 200)
        self.assertEqual(payload, self.video_bytes)
        self.assertEqual(headers["Accept-Ranges"], "bytes")
        code, headers, payload = self.request("GET", "/media/v001/review.mp4", headers={"Range": "bytes=99999-"}, raw=True)
        self.assertEqual(code, 416)
        self.assertEqual(headers["Content-Range"], f"bytes */{len(self.video_bytes)}")
        code, _, _ = self.request("GET", "/media/v002/review.mp4", raw=True)
        self.assertEqual(code, 404)

    def test_unknown_route_404_and_no_path_traversal(self) -> None:
        for path in ["/api/nope", "/%2e%2e/README.md", "/media/v001/%2e%2e/%2e%2e/manifest.json", "/styles.css/../../etc/passwd"]:
            with self.subTest(path=path):
                code, _, _ = self.request("GET", path, raw=True)
                self.assertEqual(code, 404)

    def test_security_headers_and_loopback_only(self) -> None:
        code, headers, payload = self.request("GET", "/api/state", raw=True)
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("Cache-Control"), "no-store")
        self.assertEqual(headers.get("Referrer-Policy"), "no-referrer")
        with self.assertRaises(ValueError):
            create_server(self.ws, self.project, host="0.0.0.0", port=0)

    def test_state_marks_outdated_comments_for_newer_version(self) -> None:
        self.store.add_comment(1, "user", "Old note", {"kind": "moment", "start": 1.0})
        src = self.root / "render2.mp4"
        src.write_bytes(self.video_bytes + b"v2")
        self.store.publish_version(2, src, manifest(title="Review Demo v2"))
        code, state = self.request("GET", "/api/state?version=2")
        self.assertEqual(code, 200)
        self.assertEqual(state["version"], 2)
        self.assertEqual(state["current_version"], 2)
        self.assertEqual(state["versions"], [1, 2])
        self.assertEqual(state["comments"][0]["version"], 1)
        self.assertTrue(state["comments"][0]["outdated"])
        code, state = self.request("GET", "/api/state?version=1")
        self.assertEqual(state["version"], 1)
        self.assertEqual(state["manifest"]["title"], "Review Demo")


def comment_from(response):
    return response["comment"]


if __name__ == "__main__":
    unittest.main()
