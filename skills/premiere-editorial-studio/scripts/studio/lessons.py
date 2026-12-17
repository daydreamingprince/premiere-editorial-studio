from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any

from .errors import ValidationError
from .util import utc_now
from .workspace import Workspace

SCOPES = {"project", "profile", "studio"}
STATUSES = {"candidate", "approved", "rejected", "superseded"}


def _ledger_path(ws: Workspace) -> Path:
    return ws.knowledge_dir() / "lessons.jsonl"


def _nonempty_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"Lesson field '{field}' must be non-empty text.")
    return value.strip()


def append_lesson(ws: Workspace, record: dict[str, Any]) -> Path:
    if not isinstance(record, dict):
        raise ValidationError("Lesson must be an object.")
    scope = record.get("scope")
    if scope not in SCOPES:
        raise ValidationError(f"Lesson scope must be one of: {', '.join(sorted(SCOPES))}")
    status = record.get("status", "candidate")
    if status not in STATUSES:
        raise ValidationError(f"Lesson status must be one of: {', '.join(sorted(STATUSES))}")
    observation = _nonempty_text(record.get("observation"), "observation")
    proposal = _nonempty_text(record.get("proposal"), "proposal")
    evidence = record.get("evidence")
    if not evidence:
        raise ValidationError("Every lesson needs recorded evidence; one observation without support is not enough.")
    row = {
        "id": f"les_{utc_now().replace('-', '').replace(':', '').replace('T', '_').rstrip('Z')}_{uuid.uuid4().hex[:8]}",
        "created_at": utc_now(),
        "scope": scope,
        "project": record.get("project"),
        "status": status,
        "observation": observation,
        "evidence": evidence,
        "proposal": proposal,
        "confidence": record.get("confidence", "low"),
    }
    path = _ledger_path(ws)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(row, ensure_ascii=False) + "\n"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line)
        handle.flush()
        os.fsync(handle.fileno())
    return path


def list_lessons(ws: Workspace, status: str | None = None) -> list[dict[str, Any]]:
    if status is not None and status not in STATUSES:
        raise ValidationError(f"Lesson status must be one of: {', '.join(sorted(STATUSES))}")
    path = _ledger_path(ws)
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValidationError(f"Lessons ledger is corrupt at line {number}; refusing to skip it silently.") from exc
        if status is None or row.get("status") == status:
            rows.append(row)
    return rows
