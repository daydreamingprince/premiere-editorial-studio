from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

from .errors import ValidationError
from .util import atomic_write_json, utc_now
from .workspace import Workspace

PROFILE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
PROFILES_DIR = Path(__file__).resolve().parents[2] / "profiles"
AUTONOMY_MODES = {"autonomous_then_review", "review_before_delivery"}
HUMAN_REVIEW_STATES = {"not_reviewed", "awaiting_human_review", "changes_requested", "approved"}


def default_brief(project: str) -> dict[str, Any]:
    now = utc_now()
    return {
        "schema_version": 1,
        "project": project,
        "title": project,
        "goal": None,
        "audience": None,
        "platforms": [],
        "deliverables": [],
        "target_duration_s": None,
        "tone": [],
        "style_profile": None,
        "references": [],
        "must_keep": [],
        "never_do": [],
        "caption_language": None,
        "rights": {"footage": "user_supplied_unknown_license", "music": "unknown", "fonts": "unknown"},
        "assumptions": [],
        "autonomy_mode": "autonomous_then_review",
        "human_review_status": "not_reviewed",
        "created_at": now,
        "updated_at": now,
    }


def validate_profile_id(profile_id: str) -> str:
    if not isinstance(profile_id, str) or not PROFILE_ID_RE.fullmatch(profile_id):
        raise ValidationError("Style profile id must contain only lowercase letters, digits and hyphens.")
    return profile_id


def load_profile(profile_id: str) -> dict[str, Any]:
    cleaned = validate_profile_id(profile_id)
    path = PROFILES_DIR / f"{cleaned}.json"
    if not path.is_file():
        raise ValidationError(f"Unknown style profile: {cleaned}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValidationError(f"Style profile '{cleaned}' is not valid JSON.") from exc


def list_profiles() -> list[str]:
    return sorted(p.stem for p in PROFILES_DIR.glob("*.json") if PROFILE_ID_RE.fullmatch(p.stem))


def validate_brief(brief: dict[str, Any], project: str) -> None:
    if not isinstance(brief, dict):
        raise ValidationError("Brief must be a JSON object.")
    if brief.get("project") != project:
        raise ValidationError("Brief project must match the target project.")
    if brief.get("schema_version") != 1:
        raise ValidationError("Unsupported brief schema version.")
    if brief.get("autonomy_mode") not in AUTONOMY_MODES:
        raise ValidationError(f"autonomy_mode must be one of: {', '.join(sorted(AUTONOMY_MODES))}")
    if brief.get("human_review_status") not in HUMAN_REVIEW_STATES:
        raise ValidationError("Invalid human_review_status.")
    for key in ["platforms", "deliverables", "tone", "references", "must_keep", "never_do", "assumptions"]:
        if not isinstance(brief.get(key), list):
            raise ValidationError(f"Brief field '{key}' must be a list.")
    if brief.get("style_profile") is not None:
        load_profile(brief["style_profile"])
    if not isinstance(brief.get("rights"), dict):
        raise ValidationError("Brief field 'rights' must be an object.")


def save_brief(ws: Workspace, project: str, brief: dict[str, Any]) -> Path:
    ws.source_dir(project)
    validate_brief(brief, project)
    state = ws.ensure_state(project)
    data = copy.deepcopy(brief)
    data["updated_at"] = utc_now()
    if not data.get("created_at"):
        data["created_at"] = data["updated_at"]
    path = state / "brief.json"
    atomic_write_json(path, data)
    return path


def load_brief(ws: Workspace, project: str) -> dict[str, Any]:
    path = ws.state_dir(project) / "brief.json"
    if not path.is_file():
        raise ValidationError(f"No brief exists yet for '{project}'. Create one with default_brief() or the brief command.")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValidationError("Saved brief is not valid JSON.") from exc
