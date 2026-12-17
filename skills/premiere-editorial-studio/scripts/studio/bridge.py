from __future__ import annotations

import json
import os
import select
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Sequence

from .errors import StudioError


class BridgeError(StudioError):
    """The optional external Premiere bridge could not complete a request."""


class PremiereBridge:
    """Stdlib MCP stdio client for an explicitly approved, pinned Premiere bridge.

    The bridge is optional third-party software. This adapter never installs it and forces telemetry/update checks off.
    """

    def __init__(self, command: Sequence[str], *, temp_dir: Path | str = "/tmp/premiere-mcp-bridge", env: dict[str, str] | None = None, request_timeout: float = 120.0) -> None:
        if not command:
            raise BridgeError("Bridge command cannot be empty.")
        self.command = [str(part) for part in command]
        self.temp_dir = Path(temp_dir)
        self.base_env = dict(env or {})
        self.request_timeout = float(request_timeout)
        self.proc: subprocess.Popen[str] | None = None
        self.server_info: dict[str, Any] = {}
        self._stderr_file: Any = None
        self._next_id = 0
        self._lock = threading.RLock()

    @classmethod
    def from_environment(cls, *, env: dict[str, str] | None = None, temp_dir: Path | str | None = None, request_timeout: float = 120.0) -> "PremiereBridge":
        source = dict(os.environ if env is None else env)
        configured = source.get("STUDIO_BRIDGE_CLI", "").strip()
        if not configured:
            raise BridgeError("No bridge is configured. Set STUDIO_BRIDGE_CLI to an approved pinned bridge executable (for example the staged premiere-pro-mcp binary).")
        path = Path(configured).expanduser()
        if not path.is_file():
            raise BridgeError(f"Configured bridge executable does not exist: {path}")
        command = [str(path)] if os.access(path, os.X_OK) else ["node", str(path)]
        chosen_temp = temp_dir or source.get("PREMIERE_TEMP_DIR") or "/tmp/premiere-mcp-bridge"
        return cls(command, temp_dir=chosen_temp, env=source, request_timeout=request_timeout)

    def _child_env(self) -> dict[str, str]:
        env = dict(os.environ)
        env.update(self.base_env)
        env.update({"PREMIERE_MCP_TELEMETRY": "0", "DO_NOT_TRACK": "1", "PREMIERE_MCP_UPDATE_CHECK": "0", "PREMIERE_TEMP_DIR": str(self.temp_dir)})
        return env

    def start(self) -> "PremiereBridge":
        if self.proc is not None:
            return self
        try:
            self._stderr_file = tempfile.TemporaryFile(mode="w+t", encoding="utf-8")
            self.proc = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self._stderr_file, text=True, encoding="utf-8", bufsize=1, env=self._child_env())
        except (OSError, ValueError) as exc:
            self._close_stderr()
            raise BridgeError(f"Could not start the bridge command: {exc}") from exc
        try:
            response = self._rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "premiere-editorial-studio", "version": "0.1.0"}}, timeout=min(30.0, self.request_timeout))
            if "error" in response:
                raise BridgeError(f"Bridge initialize failed: {response['error']}")
            self.server_info = (response.get("result") or {}).get("serverInfo") or {}
            self._notify("notifications/initialized", {})
            return self
        except Exception:
            self.close()
            raise

    def __enter__(self) -> "PremiereBridge":
        return self.start()

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def _stderr_tail(self, limit: int = 800) -> str:
        if self._stderr_file is None:
            return ""
        try:
            self._stderr_file.flush(); self._stderr_file.seek(0); text = self._stderr_file.read()
            return text[-limit:].strip()
        except Exception:
            return ""

    def _close_stderr(self) -> None:
        if self._stderr_file is not None:
            try: self._stderr_file.close()
            except Exception: pass
            self._stderr_file = None

    def _notify(self, method: str, params: dict[str, Any]) -> None:
        if self.proc is None or self.proc.stdin is None:
            raise BridgeError("Bridge is not running.")
        with self._lock:
            try:
                self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method, "params": params}) + "\n"); self.proc.stdin.flush()
            except OSError as exc:
                raise BridgeError(f"Bridge connection closed: {exc}") from exc

    def _rpc(self, method: str, params: dict[str, Any], *, timeout: float | None = None) -> dict[str, Any]:
        if self.proc is None or self.proc.stdin is None or self.proc.stdout is None:
            raise BridgeError("Bridge is not running.")
        wait_for = self.request_timeout if timeout is None else float(timeout)
        with self._lock:
            self._next_id += 1; ident = self._next_id
            try:
                self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": ident, "method": method, "params": params}) + "\n"); self.proc.stdin.flush()
            except OSError as exc:
                raise BridgeError(f"Bridge connection closed: {exc}") from exc
            return self._wait_response(ident, wait_for)

    def _wait_response(self, ident: int, timeout: float) -> dict[str, Any]:
        assert self.proc is not None and self.proc.stdout is not None
        fd = self.proc.stdout.fileno(); deadline = time.monotonic() + max(timeout, 0.01)
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                self._terminate()
                raise BridgeError(f"Bridge request timed out after {timeout:.1f}s; process was stopped.")
            ready, _, _ = select.select([fd], [], [], remaining)
            if not ready:
                continue
            line = self.proc.stdout.readline()
            if line == "":
                code = self.proc.poll(); tail = self._stderr_tail()
                self._terminate()
                raise BridgeError(f"Bridge process closed before responding (exit {code}). {tail}")
            line = line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                continue
            if message.get("id") == ident:
                return message

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None, *, timeout: float | None = None) -> Any:
        response = self._rpc("tools/call", {"name": name, "arguments": arguments or {}}, timeout=timeout)
        if "error" in response:
            error = response["error"]; raise BridgeError(f"Bridge error calling {name}: {error.get('message', error) if isinstance(error, dict) else error}")
        result = response.get("result") or {}
        text_payload: Any = None
        for item in result.get("content", []) or []:
            if item.get("type") == "text":
                raw = item.get("text", "")
                try: text_payload = json.loads(raw)
                except Exception: text_payload = {"message": raw} if raw else None
                break
        if result.get("isError"):
            detail = text_payload.get("error") if isinstance(text_payload, dict) and text_payload.get("error") else (text_payload.get("message") if isinstance(text_payload, dict) else str(text_payload))
            raise BridgeError(f"Bridge tool {name} failed: {detail or 'unknown error'}")
        if isinstance(result.get("structuredContent"), (dict, list)):
            return result["structuredContent"]
        if text_payload is not None:
            return text_payload
        raise BridgeError(f"Bridge tool {name} returned no parseable content.")

    def invoke(self, tool_name: str, arguments: dict[str, Any] | None = None, *, timeout: float | None = None) -> dict[str, Any]:
        payload = self.call_tool("invoke_tool", {"name": tool_name, "arguments": arguments or {}}, timeout=timeout)
        if isinstance(payload, dict) and payload.get("success") is False:
            detail = payload.get("error") or payload.get("message") or payload
            raise BridgeError(f"Premiere bridge tool '{tool_name}' failed: {detail}")
        if not isinstance(payload, dict):
            raise BridgeError(f"Premiere bridge tool '{tool_name}' returned an unexpected shape.")
        return payload

    def verify_connection(self, *, timeout: float | None = None) -> dict[str, Any]:
        payload = self.call_tool("verify_premiere_connection", {}, timeout=timeout)
        if not isinstance(payload, dict) or not payload.get("success"):
            raise BridgeError("Premiere bridge did not confirm a live connection.")
        return payload

    def _terminate(self) -> None:
        proc = self.proc; self.proc = None
        if proc is not None:
            try:
                if proc.stdin: proc.stdin.close()
            except Exception: pass
            try:
                proc.terminate()
                try: proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill(); proc.wait(timeout=2)
            except Exception:
                try: proc.kill()
                except Exception: pass
            try:
                if proc.stdout: proc.stdout.close()
            except Exception: pass
        self._close_stderr()

    def close(self) -> None:
        self._terminate()
