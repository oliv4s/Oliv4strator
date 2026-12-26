"""Per-session objective ledger. Stores goals and evidence links; executes no actions."""
from __future__ import annotations

from pathlib import Path
import json
import re
from uuid import uuid4

import casebook
from .common import atomic_json, safe_id

STATUSES = {"pending", "in_progress", "partial", "answered", "verified", "blocked"}
GOAL_TYPES = {"analysis", "practical"}
GOAL_ID = re.compile(r"g-[0-9a-f]{12}\Z")


def _path(repo: Path, case_id: str, session_id: str) -> Path:
    case_dir = casebook.engagement_dir(Path(repo), case_id)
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


def is_resolved(row: dict) -> bool:
    """Completion state, distinct from an independent correctness grade."""
    return row["status"] == "verified" or (
        row["status"] == "answered" and row.get("goal_type") == "analysis"
        and bool(row.get("answer", "").strip()))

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
        target_id = request.get("target_id")
        goal_type = request.get("goal_type", "practical")
        if goal_type not in GOAL_TYPES:
            raise ValueError("Invalid goal_type")
        if not isinstance(description, str) or not 8 <= len(description.strip()) <= 500:
            raise ValueError("Goal description must contain 8..500 characters")
        if not isinstance(expected, str) or len(expected) > 300:
            raise ValueError("expected_evidence must be at most 300 characters")
        if target_id is not None:
            casebook.canonical_case_id(target_id)
        if len(data["goals"]) >= 30:
            raise ValueError("Maximum 30 goals per session")
        duplicate = next((row for row in data["goals"]
                          if row["description"].casefold() == description.strip().casefold()
                          and row.get("target_id") == target_id), None)
        if duplicate:
            return {"goal": duplicate, "existing": True}
        row = {"goal_id": "g-" + uuid4().hex[:12], "description": description.strip(),
               "expected_evidence": expected.strip(), "target_id": target_id,
               "status": "pending", "goal_type": goal_type, "answer": "",
               "evidence_ids": [], "evidence_refs": [], "note": ""}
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
        goal_type = request.get("goal_type", row.get("goal_type", "practical"))
        if goal_type not in GOAL_TYPES:
            raise ValueError("Invalid goal_type")
        answer = request.get("answer", row.get("answer", ""))
        if not isinstance(answer, str) or len(answer) > 8000:
            raise ValueError("answer must be at most 8000 characters")
        if status == "answered" and (goal_type != "analysis" or not answer.strip()):
            raise ValueError("answered requires an analysis goal and a substantive answer")
        evidence_id = request.get("evidence_id")
        note = request.get("note", "")
        if not isinstance(note, str) or len(note) > 500:
            raise ValueError("note must be at most 500 characters")
        if evidence_id:
            if not isinstance(evidence_id, str) or evidence_id not in casebook.event_ids(Path(repo), case_id):
                raise ValueError("Evidence ID does not exist in this case")
            event = json.loads(casebook.event_file(Path(repo), case_id, evidence_id).read_text(encoding="utf-8"))
            if casebook.named_case_id(case_id) and event.get("session_id") != session_id:
                raise ValueError("Evidence belongs to another session")
            if row.get("target_id") and event.get("target_id") != row["target_id"]:
                raise ValueError("Evidence belongs to another target")
            if event.get("kind") not in {"observation", "code_finding", "program_finding"}:
                raise ValueError("Goal verification requires an observation or finding event")
            if evidence_id not in row["evidence_ids"]:
                row["evidence_ids"].append(evidence_id)
                row.setdefault("evidence_refs", []).append({
                    "id": evidence_id, "target": event.get("target_id"),
                    "session": event.get("session_id") or session_id})
        if status == "verified" and not row["evidence_ids"]:
            raise ValueError("A goal cannot be verified without evidence from this case")
        if status == "partial" and not row["evidence_ids"]:
            raise ValueError("A partial goal requires evidence from this case")
        row["status"] = status
        row["goal_type"] = goal_type
        row["answer"] = answer.strip()
        row["note"] = note.strip()
    else:
        raise ValueError("Use action list, add or update")
    atomic_json(path, data)
    return {"goal": row, "existing": False, "ledger": str(path)}
