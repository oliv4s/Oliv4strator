"""Launcher-bound scope storage. A session never inherits the repository-global scope."""
from __future__ import annotations

import ipaddress
import json
import os
from pathlib import Path
import re

import casebook
import scope_target

SESSION_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")


def identity() -> tuple[str, str] | None:
    case_id = os.environ.get("OLIVA_CASE_ID", "").strip()
    session_id = os.environ.get("OLIVA_SESSION_ID", "").strip()
    if not case_id and not session_id:
        return None
    if not case_id or not session_id or not SESSION_RE.fullmatch(session_id):
        raise ValueError("Incomplete or invalid Oliva launcher identity")
    return case_id, session_id


def path_for(root: Path, case_id: str, session_id: str) -> Path:
    case_dir = casebook.engagement_dir(Path(root), case_id)
    if not SESSION_RE.fullmatch(session_id):
        raise ValueError("Invalid session identifier")
    return case_dir / "sessions" / session_id / "scope.json"


def active_path(root: Path) -> Path:
    current = identity()
    if current is None:
        return Path(root) / "scope.json"
    return path_for(Path(root), *current)


def read(root: Path) -> dict:
    current = identity()
    path = active_path(root)
    if not path.exists():
        if current is not None:
            return {}
        return {}
    if path.is_symlink():
        raise ValueError("Scope file cannot be a symlink")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Scope file must contain an object")
    if current is not None:
        case_id, session_id = current
        actual = scope_target.active_case_id(data)
        if actual is not None:
            casebook.canonical_case_id(actual)
        if actual is not None and not casebook.named_case_id(case_id) and actual != case_id:
            raise ValueError("Session scope does not match launcher case; refusing stale scope")
        meta = data.get("_oliva_session")
        if not isinstance(meta, dict) or meta.get("case_id") != case_id or meta.get("session_id") != session_id:
            raise ValueError("Session scope identity mismatch; refusing stale scope")
    return data


def read_for(root: Path, case_id: str, session_id: str) -> dict:
    """Read and validate an explicit session scope without relying on process env."""
    path = path_for(Path(root), case_id, session_id)
    if not path.exists():
        return {}
    if path.is_symlink():
        raise ValueError("Scope file cannot be a symlink")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Scope file must contain an object")
    meta = data.get("_oliva_session")
    if not isinstance(meta, dict) or meta.get("case_id") != case_id or meta.get("session_id") != session_id:
        raise ValueError("Session scope identity mismatch; refusing stale scope")
    actual = scope_target.active_case_id(data)
    if actual is not None:
        casebook.canonical_case_id(actual)
    if actual is not None and not casebook.named_case_id(case_id) and actual != case_id:
        raise ValueError("Session scope target mismatch; refusing stale scope")
    return data


def write(root: Path, data: dict) -> Path:
    current = identity()
    if current is None:
        path = Path(root) / "scope.json"
        casebook.atomic_json(path, data)
        return path
    case_id, session_id = current
    actual = scope_target.active_case_id(data)
    if actual is None or (not casebook.named_case_id(case_id) and actual != case_id):
        raise ValueError("Requested scope target must match the active launcher case")
    casebook.canonical_case_id(actual)
    value = dict(data)
    value["_oliva_session"] = {"case_id": case_id, "session_id": session_id}
    path = path_for(Path(root), case_id, session_id)
    casebook.atomic_json(path, value)
    return path


def initialize(root: Path, case_id: str, session_id: str) -> dict:
    """Create an isolated scope; an IP passed as --case is the explicit target selector."""
    path = path_for(Path(root), case_id, session_id)
    if path.exists():
        if path.is_symlink():
            raise ValueError("Session scope cannot be a symlink")
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Existing session scope is invalid")
        meta = data.get("_oliva_session")
        if not isinstance(meta, dict) or meta.get("case_id") != case_id or meta.get("session_id") != session_id:
            raise ValueError("Existing session scope identity mismatch")
        actual = scope_target.active_case_id(data)
        if actual is not None and not casebook.named_case_id(case_id) and actual != case_id:
            raise ValueError("Existing session scope target mismatch")
        return {"created": False, "scope": data, "path": str(path)}
    target_ip = None
    try:
        address = ipaddress.ip_address(case_id)
        if address.version == 4 and not (address.is_loopback or address.is_unspecified or address.is_multicast):
            target_ip = str(address)
    except ValueError:
        pass
    if target_ip:
        base = {"profile": "LAB", "engagement_mode": "lab_machine", "target_ip": target_ip,
                "target_url": None, "start_path": None,
                "authorization_note": "Target supplied explicitly through oliva_run --case; verify lab authorization and rules before interaction.",
                "allowed_hosts": [], "external_allowlist": []}
        value = dict(base)
        value["_oliva_session"] = {"case_id": case_id, "session_id": session_id}
        casebook.atomic_json(path, value)
        return {"created": True, "scope": value, "path": str(path),
                "operator_review_required": True}
    return {"created": True, "scope": {}, "path": str(path),
            "operator_review_required": True}
