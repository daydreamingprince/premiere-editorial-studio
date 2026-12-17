from __future__ import annotations

import json
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from .errors import ValidationError
from .review import ReviewStore
from .workspace import Workspace

WEB_DIR = Path(__file__).resolve().parent / "web"
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}
MEDIA_RE = re.compile(r"^/media/v([0-9]{3,})/review\.mp4$")
COMMENT_RE = re.compile(r"^/api/comments/([^/]+)$")
MAX_JSON_BYTES = 20_000

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}
CSP = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"


class ApiProblem(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


class ReviewHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], store: ReviewStore, project: str, default_version: int | None, web_dir: Path = WEB_DIR) -> None:
        self.store = store
        self.project = project
        self.default_version = default_version
        self.web_dir = web_dir
        super().__init__(address, ReviewRequestHandler)


class ReviewRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: ReviewHTTPServer

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - stdlib signature
        return

    def _send_json(self, status: int, payload: dict[str, Any], extra: dict[str, str] | None = None) -> None:
        body = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        self._send_bytes(status, body, "application/json; charset=utf-8", extra)

    def _send_bytes(self, status: int, body: bytes, content_type: str, extra: dict[str, str] | None = None, include_csp: bool = False) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for key, value in SECURITY_HEADERS.items():
            self.send_header(key, value)
        if include_csp:
            self.send_header("Content-Security-Policy", CSP)
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _problem(self, status: int, code: str, message: str) -> None:
        if status >= 400 and self.command in {"POST", "PATCH", "PUT"}:
            # An early rejection may leave an unread request body; do not reuse this connection.
            self.close_connection = True
        self._send_json(status, {"ok": False, "error": {"code": code, "message": message}})

    def _path(self) -> tuple[str, dict[str, list[str]]]:
        parsed = urlparse(self.path)
        return unquote(parsed.path), parse_qs(parsed.query)

    def _check_origin(self) -> None:
        origin = self.headers.get("Origin")
        if origin is None:
            return
        host = self.headers.get("Host")
        expected = f"http://{host}"
        if origin.rstrip("/") != expected:
            raise ApiProblem(403, "forbidden_origin", "Cross-origin review writes are not allowed.")

    def _read_json(self) -> dict[str, Any]:
        if self.headers.get_content_type() != "application/json":
            raise ApiProblem(415, "unsupported_media_type", "Requests must use Content-Type: application/json.")
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise ApiProblem(411, "length_required", "Content-Length is required.")
        try:
            length = int(raw_length)
        except ValueError as exc:
            raise ApiProblem(400, "invalid_length", "Content-Length must be an integer.") from exc
        if length < 0:
            raise ApiProblem(400, "invalid_length", "Content-Length cannot be negative.")
        if length > MAX_JSON_BYTES:
            raise ApiProblem(413, "payload_too_large", f"JSON body exceeds {MAX_JSON_BYTES} bytes.")
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise ApiProblem(400, "incomplete_body", "Request body was incomplete.")
        try:
            data = json.loads(raw.decode("utf-8")) if raw else None
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ApiProblem(400, "invalid_json", "Body must be valid UTF-8 JSON.") from exc
        if not isinstance(data, dict):
            raise ApiProblem(400, "invalid_json", "Body must be a JSON object.")
        return data

    def _version_param(self, query: dict[str, list[str]]) -> int:
        values = query.get("version")
        if not values:
            if self.server.default_version is not None:
                return self.server.default_version
            current = self.server.store.current_version()
            if current is None:
                raise ApiProblem(404, "version_not_found", "No review version has been published.")
            return current
        try:
            version = int(values[0])
        except ValueError as exc:
            raise ApiProblem(400, "invalid_version", "version must be an integer.") from exc
        if version < 1:
            raise ApiProblem(400, "invalid_version", "version must be positive.")
        return version

    def _state(self, query: dict[str, list[str]]) -> dict[str, Any]:
        store = self.server.store
        version = self._version_param(query)
        try:
            manifest = store.load_manifest(version)
        except ValidationError as exc:
            raise ApiProblem(404, "version_not_found", str(exc)) from exc
        manifest = dict(manifest)
        manifest["video_url"] = f"/media/v{version:03d}/review.mp4"
        return {
            "ok": True,
            "project": store.project,
            "title": manifest.get("title"),
            "version": version,
            "current_version": store.current_version(),
            "versions": store.version_numbers(),
            "manifest": manifest,
            "comments": store.list_comments(include_outdated=True),
            "summary": store.summary(version),
            "poll_interval_ms": 1500,
        }

    def do_GET(self) -> None:  # noqa: N802
        try:
            path, query = self._path()
            if path == "/api/health":
                self._send_json(200, {"ok": True, "service": "premiere-editorial-studio-review", "project": self.server.project, "current_version": self.server.store.current_version()})
                return
            if path == "/api/state":
                self._send_json(200, self._state(query))
                return
            if path == "/api/comments":
                version = self._version_param(query) if "version" in query else None
                status_values = query.get("status")
                status = status_values[0] if status_values else None
                rows = self.server.store.list_comments(version=version, status=status)
                self._send_json(200, {"ok": True, "comments": rows})
                return
            media = MEDIA_RE.fullmatch(path)
            if media:
                self._serve_media(int(media.group(1)))
                return
            if path in STATIC_FILES:
                self._serve_static(path)
                return
            raise ApiProblem(404, "not_found", "No such local review resource.")
        except ApiProblem as exc:
            self._problem(exc.status, exc.code, exc.message)
        except ValidationError as exc:
            self._problem(400, "validation_error", str(exc))

    def do_HEAD(self) -> None:  # noqa: N802
        self.do_GET()

    def do_POST(self) -> None:  # noqa: N802
        try:
            path, _ = self._path()
            if path != "/api/comments":
                raise ApiProblem(404, "not_found", "No such local review endpoint.")
            self._check_origin()
            payload = self._read_json()
            allowed = {"version", "body", "anchor", "parent_id", "author"}
            unknown = set(payload) - allowed
            if unknown:
                raise ApiProblem(400, "unknown_fields", f"Unknown comment fields: {', '.join(sorted(unknown))}")
            store = self.server.store
            version = payload.get("version") if "version" in payload else self._version_param({})
            if isinstance(version, bool) or not isinstance(version, int):
                raise ApiProblem(400, "invalid_version", "version must be an integer.")
            try:
                manifest = store.load_manifest(version)
                parent_id = payload.get("parent_id")
                if parent_id is not None and not isinstance(parent_id, str):
                    raise ValidationError("parent_id must be text.")
                anchor = payload.get("anchor")
                if parent_id is not None and anchor is not None:
                    raise ValidationError("Replies inherit their parent anchor; omit anchor.")
                comment = store.add_comment(version, "user", payload.get("body"), anchor=anchor, parent_id=parent_id)
            except ValidationError as exc:
                if "does not exist" in str(exc) and "version" not in str(exc).lower():
                    raise
                raise ApiProblem(400, "validation_error", str(exc)) from exc
            self._send_json(201, {"ok": True, "comment": comment})
        except ApiProblem as exc:
            self._problem(exc.status, exc.code, exc.message)
        except ValidationError as exc:
            self._problem(400, "validation_error", str(exc))

    def do_PATCH(self) -> None:  # noqa: N802
        try:
            path, _ = self._path()
            match = COMMENT_RE.fullmatch(path)
            if not match:
                raise ApiProblem(404, "not_found", "No such local review endpoint.")
            comment_id = match.group(1)
            self._check_origin()
            try:
                self.server.store.get_comment(comment_id)
            except ValidationError as exc:
                raise ApiProblem(404, "comment_not_found", "That comment no longer exists.") from exc
            payload = self._read_json()
            allowed = {"body", "status", "resolution_note"}
            unknown = set(payload) - allowed
            if unknown:
                raise ApiProblem(400, "unknown_fields", f"Unknown edit fields: {', '.join(sorted(unknown))}")
            if not payload:
                raise ApiProblem(400, "empty_edit", "Provide body, status or resolution_note.")
            try:
                updated = self.server.store.update_comment(comment_id, body=payload.get("body"), status=payload.get("status"), author="user", resolution_note=payload.get("resolution_note"))
            except ValidationError as exc:
                raise ApiProblem(400, "validation_error", str(exc)) from exc
            self._send_json(200, {"ok": True, "comment": updated})
        except ApiProblem as exc:
            self._problem(exc.status, exc.code, exc.message)
        except ValidationError as exc:
            self._problem(400, "validation_error", str(exc))

    def _method_not_allowed(self) -> None:
        self._send_json(405, {"ok": False, "error": {"code": "method_not_allowed", "message": "Method not allowed on this local review server."}}, {"Allow": "GET, HEAD, POST, PATCH"})

    do_PUT = _method_not_allowed  # type: ignore[assignment]
    do_DELETE = _method_not_allowed  # type: ignore[assignment]
    do_OPTIONS = _method_not_allowed  # type: ignore[assignment]

    def _serve_static(self, key: str) -> None:
        filename, content_type = STATIC_FILES[key]
        path = (self.server.web_dir / filename).resolve()
        try:
            path.relative_to(self.server.web_dir.resolve())
        except ValueError as exc:
            raise ApiProblem(404, "not_found", "No such review asset.") from exc
        if not path.is_file():
            raise ApiProblem(404, "not_found", "Review interface assets are not installed.")
        self._send_bytes(200, path.read_bytes(), content_type, include_csp=True)

    def _serve_media(self, version: int) -> None:
        store = self.server.store
        if version not in store.version_numbers():
            raise ApiProblem(404, "media_not_found", "No video exists for that review version.")
        path = store.review_video_path(version)
        if not path.is_file():
            raise ApiProblem(404, "media_not_found", "The review video file is missing.")
        size = path.stat().st_size
        range_header = self.headers.get("Range")
        start, end = 0, size - 1
        status = 200
        if range_header is not None:
            if not range_header.startswith("bytes=") or "," in range_header or size == 0:
                self._range_not_satisfiable(size)
                return
            spec = range_header[6:].strip()
            try:
                if spec.startswith("-"):
                    suffix = int(spec[1:])
                    if suffix <= 0:
                        raise ValueError
                    start = max(0, size - suffix)
                    end = size - 1
                else:
                    left, right = spec.split("-", 1)
                    start = int(left) if left else 0
                    end = int(right) if right else size - 1
                    end = min(end, size - 1)
            except (ValueError, TypeError):
                self._range_not_satisfiable(size)
                return
            if start < 0 or start >= size or end < start:
                self._range_not_satisfiable(size)
                return
            status = 206
        self.send_response(status)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(max(0, end - start + 1)))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        for key, value in SECURITY_HEADERS.items():
            self.send_header(key, value)
        self.end_headers()
        if self.command == "HEAD" or size == 0:
            return
        remaining = end - start + 1
        try:
            with path.open("rb") as handle:
                handle.seek(start)
                while remaining > 0:
                    chunk = handle.read(min(65_536, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _range_not_satisfiable(self, size: int) -> None:
        body = json.dumps({"ok": False, "error": {"code": "range_not_satisfiable", "message": "Requested byte range is outside the review video."}}).encode("utf-8")
        self._send_bytes(416, body, "application/json; charset=utf-8", {"Content-Range": f"bytes */{size}"})


def create_server(ws: Workspace, project: str, host: str = "127.0.0.1", port: int = 0, version: int | None = None) -> tuple[ReviewHTTPServer, str]:
    if host not in {"127.0.0.1", "localhost"}:
        raise ValueError("The review server may bind only to loopback (127.0.0.1 or localhost).")
    if isinstance(port, bool) or not isinstance(port, int) or not (0 <= port <= 65535):
        raise ValueError("port must be an integer between 0 and 65535.")
    store = ReviewStore(ws, project)
    if version is not None:
        store.load_manifest(version)
    elif store.current_version() is None:
        raise ValidationError(f"No review version has been published for '{project}'.")
    server = ReviewHTTPServer((host, port), store, project, version)
    actual_port = server.server_address[1]
    return server, f"http://{host}:{actual_port}"
