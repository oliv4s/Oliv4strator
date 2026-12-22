"""Per-session objective ledger. Stores goals and evidence links; executes no actions."""
from __future__ import annotations

from pathlib import Path
import json
import re
from uuid import uuid4

import casebook
from .common import atomic_json, safe_id

STATUSES = {"pending", "in_progress", "verified", "blocked"}
GOAL_ID = re.compile(r"g-[0-9a-f]{12}\Z")


def _path(repo: Path, case_id: str, session_id: str) -> Path:
    case_dir = casebook.case_dir(Path(repo), case_id)
    safe_id(session_id)
    return case_dir / "sessions" / session_id / "goals.json"


def _read(path: Path, case_id: str, session_id: str) -> dict:
    if not path.exists():
        return {"schema": "oliva-goals-v1", "case_id": case_id,
                "session_id": session_id, "goals": []}
    if path.is_symlink():
        raise ValueError("Goals ledger cannot be a symlink")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != "oliva-goals-v1" or \
       data.get("case_id") != case_id or data.get("session_id") != session_id or \
       not isinstance(data.get("goals"), list):
        raise ValueError("Goals ledger identity or schema mismatch")
    return data


def operate(repo: Path, case_id: str, session_id: str, request: dict) -> dict:
    if not isinstance(request, dict):
        raise ValueError("Goal request must be an object")
    path = _path(repo, case_id, session_id)
    data = _read(path, case_id, session_id)
    action = request.get("action")
    if action == "list":
        return {"case_id": case_id, "session_id": session_id,
                "goals": data["goals"], "counts": {
                    state: sum(row["status"] == state for row in data["goals"])
                    for state in STATUSES}}
    if action == "add":
        description = request.get("description")
        expected = request.get("expected_evidence", "")
        if not isinstance(description, str) or not 8 <= len(description.strip()) <= 500:
            raise ValueError("Goal description must contain 8..500 characters")
        if not isinstance(expected, str) or len(expected) > 300:
            raise ValueError("expected_evidence must be at most 300 characters")
        if len(data["goals"]) >= 30:
            raise ValueError("Maximum 30 goals per session")
        duplicate = next((row for row in data["goals"]
                          if row["description"].casefold() == description.strip().casefold()), None)
        if duplicate:
            return {"goal": duplicate, "existing": True}
        row = {"goal_id": "g-" + uuid4().hex[:12], "description": description.strip(),
               "expected_evidence": expected.strip(), "status": "pending",
               "evidence_ids": [], "note": ""}
        data["goals"].append(row)
    elif action == "update":
        goal_id = request.get("goal_id")
        if not isinstance(goal_id, str) or not GOAL_ID.fullmatch(goal_id):
            raise ValueError("Invalid goal_id")
        row = next((item for item in data["goals"] if item["goal_id"] == goal_id), None)
        if row is None:
            raise ValueError("Goal not found in this session")
        status = request.get("status")
        if status not in STATUSES:
            raise ValueError("Invalid goal status")
        evidence_id = request.get("evidence_id")
        note = request.get("note", "")
        if not isinstance(note, str) or len(note) > 500:
            raise ValueError("note must be at most 500 characters")
        if evidence_id:
            if not isinstance(evidence_id, str) or evidence_id not in casebook.event_ids(Path(repo), case_id):
                raise ValueError("Evidence ID does not exist in this case")
            event_path = casebook.case_dir(Path(repo), case_id) / "events" / (evidence_id + ".json")
            if event_path.is_symlink():
                raise ValueError("Evidence event cannot be a symlink")
            event = json.loads(event_path.read_text(encoding="utf-8"))
            if event.get("kind") not in {"observation", "code_finding", "program_finding"}:
                raise ValueError("Goal verification requires an observation or finding event")
            if evidence_id not in row["evidence_ids"]:
                row["evidence_ids"].append(evidence_id)
        if status == "verified" and not row["evidence_ids"]:
            raise ValueError("A goal cannot be verified without evidence from this case")
        row["status"] = status
        row["note"] = note.strip()
    else:
        raise ValueError("Use action list, add or update")
    atomic_json(path, data)
    return {"goal": row, "existing": False, "ledger": str(path)}
