"""Record bounded offline evidence in a named, launcher-bound engagement."""
from __future__ import annotations

from pathlib import Path

import casebook
import session_scope
from . import artifacts

SOURCE_TYPES = {"public_reference", "provided_material", "local_artifact", "operator_report"}


def _text(value: object, label: str, minimum: int, maximum: int) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text")
    result = value.strip()
    if not minimum <= len(result) <= maximum or "\x00" in result:
        raise ValueError(f"{label} must contain {minimum}..{maximum} characters")
    return result


def record(repo: Path, case_id: str, session_id: str, request: dict) -> dict:
    """Store a source review without assigning it to a lab IP or contacting it."""
    if not casebook.named_case_id(case_id):
        raise ValueError("Offline case evidence requires a named engagement")
    if session_scope.identity() != (case_id, session_id):
        raise ValueError("Offline case evidence requires the active launcher identity")
    if artifacts.status(Path(repo), case_id, session_id).get("state") != "active":
        raise ValueError("Offline case evidence requires an active workspace")
    source_type = request.get("source_type")
    if source_type not in SOURCE_TYPES:
        raise ValueError("Invalid offline evidence source type")
    reference = _text(request.get("reference"), "reference", 3, 500)
    observation = _text(request.get("observation"), "observation", 12, 1200)
    limitation = _text(request.get("limitation", ""), "limitation", 0, 500)
    event = casebook.record_event(Path(repo), case_id, "observation", {
        "source_type": source_type, "reference": reference,
        "observation": observation, "limitation": limitation,
        "evidence_scope": "case", "provenance": "offline source review",
    })
    return {"evidence_id": event["event_id"], "case_id": case_id,
            "session_id": session_id, "evidence_scope": "case",
            "source_type": source_type}
