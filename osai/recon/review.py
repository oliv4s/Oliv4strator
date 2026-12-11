"""Offline review of already-captured AI/API reconnaissance observations.

No network I/O, subprocesses, or execution of target content. A review of historical
logs CANNOT enforce limits on external tools; these findings are advisory and
must not be presented as live Codex/Claude enforcement.
"""

from __future__ import annotations

from collections import Counter, deque
from datetime import datetime, timezone
import ipaddress
import json
from pathlib import Path
import re
from typing import Any

MAX_BYTES = 2_000_000
MAX_EVENTS = 10_000
METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}
SAFE_PATH = re.compile(r"/[A-Za-z0-9._~/-]{0,180}\Z")
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,90}\Z")


def _time(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError("Every event requires a UTC timestamp")
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Invalid ISO-8601 timestamp") from exc
    if stamp.tzinfo is None:
        raise ValueError("Timestamps must contain a UTC offset")
    return stamp.astimezone(timezone.utc)


def _integer(value: Any, label: str, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label} must be an integer between {low} and {high}")
    return value


def _id(value: Any, label: str) -> str:
    if not isinstance(value, str) or not SAFE_ID.fullmatch(value):
        raise ValueError(f"Invalid {label}")
    return value


def _path(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("Invalid path")
    # Do not expose query strings: they may contain authentication material.
    raw = value.split("?", 1)[0].split("#", 1)[0]
    if not SAFE_PATH.fullmatch(raw) or "//" in raw or ".." in raw.split("/"):
        raise ValueError("Only safe relative HTTP paths are accepted")
    return raw


def load_capture(path: Path) -> dict[str, Any]:
    """Load a strictly-bounded local JSON capture. Never follow symlinks."""
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Expected a real, regular, unlinked local capture file")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Capture exceeds maximum size")
    try:
        capture = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid UTF-8/JSON capture") from exc
    if not isinstance(capture, dict):
        raise ValueError("Capture must be a JSON object")
    return capture


def review(capture: dict[str, Any], *, expected_case: str, expected_session: str) -> dict[str, Any]:
    """Review historical events; stop signals require operator action, not automation."""
    expected_case = _id(expected_case, "expected case")
    expected_session = _id(expected_session, "expected session")
    meta = capture.get("scope")
    events = capture.get("events")
    if not isinstance(meta, dict) or not isinstance(events, list) or len(events) > MAX_EVENTS:
        raise ValueError("Expected scope object and up to 10000 events")
    case = _id(meta.get("case_id"), "capture case")
    session = _id(meta.get("session_id"), "capture session")
    target = _id(meta.get("target"), "capture target")
    # Test fixtures may use reserved test-network addresses. Production scope must
    # still be explicitly supplied by the operator; no discovery or reachability.
    try:
        ipaddress.ip_address(target)
    except ValueError as exc:
        raise ValueError("Target must be one literal IP address") from exc
    allowed = meta.get("allowed_ports")
    if not isinstance(allowed, list) or not allowed or len(allowed) > 40:
        raise ValueError("allowed_ports must be a non-empty bounded list")
    allowed_ports = {_integer(n, "allowed port", 1, 65535) for n in allowed}
    max_req = _integer(meta.get("max_requests"), "max_requests", 1, 10000)
    rate = meta.get("max_requests_per_second")
    if type(rate) not in (int, float) or not 0 < rate <= 20:
        raise ValueError("max_requests_per_second must be between 0 and 20")
    if not isinstance(meta.get("operator_approved"), bool):
        raise ValueError("operator_approved must be explicitly true or false")

    issues = set()
    if case != expected_case or session != expected_session:
        issues.add("session_or_case_mismatch")
    if not meta["operator_approved"]:
        issues.add("operator_approval_not_recorded")

    matrix: dict[tuple[str, int, str, str], dict[str, Any]] = {}
    counts = Counter()
    signatures = Counter()
    timestamps: list[datetime] = []
    rate_queue: deque[datetime] = deque()
    repeated_signatures: list[dict[str, Any]] = []
    scope_mismatches = 0
    max_idle_minutes = 0.0
    last_new: datetime | None = None
    errors_count = 0

    for event in events:
        if not isinstance(event, dict):
            raise ValueError("Invalid event")
        stamp = _time(event.get("at"))
        if timestamps and stamp < timestamps[-1]:
            issues.add("timestamps_not_ordered")
        timestamps.append(stamp)
        ip = _id(event.get("target"), "event target")
        port = _integer(event.get("port"), "event port", 1, 65535)
        method = event.get("method")
        if method not in METHODS:
            raise ValueError("Invalid HTTP method")
        path = _path(event.get("path"))
        status = _integer(event.get("status"), "HTTP status", 100, 599)
        if ip != target or port not in allowed_ports:
            scope_mismatches += 1
            issues.add("out_of_scope_observation")
        sig = (ip, port, method, path, status)
        signatures[sig] += 1
        if signatures[sig] == 3:
            repeated_signatures.append({"port": port, "method": method, "path": path, "status": status})
            issues.add("repeated_equivalent_observation")
        if sig not in counts:
            last_new = stamp
        elif last_new is not None:
            max_idle_minutes = max(max_idle_minutes, (stamp - last_new).total_seconds() / 60)
        counts[sig] += 1
        if status >= 500:
            errors_count += 1

        matrix_key = ip, port, method, path
        row = matrix.setdefault(matrix_key, {"target": ip, "port": port, "method": method,
                                             "path": path, "statuses": Counter(), "observations": 0,
                                             "evidence_ids": []})
        row["statuses"][str(status)] += 1
        row["observations"] += 1
        evidence_id = event.get("evidence_id")
        if evidence_id is not None:
            evidence_id = _id(evidence_id, "evidence ID")
            if evidence_id not in row["evidence_ids"] and len(row["evidence_ids"]) < 5:
                row["evidence_ids"].append(evidence_id)

        while rate_queue and (stamp - rate_queue[0]).total_seconds() >= 1:
            rate_queue.popleft()
        rate_queue.append(stamp)
        if len(rate_queue) > rate:
            issues.add("observed_rate_above_approved_limit")

    if len(events) > max_req:
        issues.add("observed_count_above_approved_limit")
    if max_idle_minutes >= 15:
        issues.add("no_new_observation_for_15_minutes")
    if len(events) == max_req:
        issues.add("approved_request_budget_exhausted")

    rows = []
    for key in sorted(matrix):
        row = matrix[key]
        code_set = set(row["statuses"])
        # Never assert a 401 proves a route exists: gateways may respond uniformly.
        interpretation = ("method_specific_difference" if len(code_set) > 1 else
                          "auth_challenge_observed_not_endpoint_proof" if "401" in code_set else
                          "method_rejected" if "405" in code_set else
                          "not_found_observed_not_proof_of_absence" if "404" in code_set else
                          "response_observed_semantics_unverified")
        rows.append({**row, "statuses": dict(sorted(row["statuses"].items())),
                     "interpretation": interpretation})

    # Describe cross-method differences without calling them vulnerabilities.
    by_path: dict[tuple[str, int, str], set[str]] = {}
    for r in rows:
        by_path.setdefault((r["target"], r["port"], r["path"]), set()).update(r["statuses"])
    method_variation = sum(len(codes) > 1 for codes in by_path.values())

    usage_summary = None
    if "usage" in capture:
        usage = capture["usage"]
        if not isinstance(usage, dict):
            raise ValueError("usage must be an object")
        usage_summary = {
            "input_tokens": _integer(usage.get("input_tokens"), "input_tokens", 0, 1_000_000_000_000),
            "output_tokens": _integer(usage.get("output_tokens"), "output_tokens", 0, 1_000_000_000_000),
            "source": "operator_reported_not_provider_verified",
        }
        usage_summary["total_tokens"] = usage_summary["input_tokens"] + usage_summary["output_tokens"]

    warning = ["Review performed offline; no network activity or target interaction occurred.",
               "HTTP status alone does not establish an endpoint's existence or its backend behavior.",
               "Budgets and scope were audited from user-provided data, NOT enforced against native client commands."]
    if "session_or_case_mismatch" in issues:
        warning.append("Case/session identifier differs from the expected invocation; do not combine cases.")
    if "out_of_scope_observation" in issues:
        warning.append("At least one recorded target or port lies outside the declared scope.")
    if "observed_count_above_approved_limit" in issues:
        warning.append("Recorded event count exceeds the declared request budget.")

    return {
        "schema_version": 1,
        "mode": "offline-capture-review",
        "case_id": case,
        "session_id": session,
        "target": target,
        "budget": {"declared_max_requests": max_req, "observed_requests": len(events),
                   "remaining_declared_requests": max(0, max_req - len(events)),
                   "rate_limit_requests_per_second": rate, "audit_only": True},
        "metrics": {"distinct_observation_signatures": len(signatures),
                    "unique_method_paths": len(matrix),
                    "paths_with_different_status_across_methods": method_variation,
                    "duplicate_observation_count": sum(n - 1 for n in signatures.values()),
                    "duplicate_fraction": round(sum(n - 1 for n in signatures.values()) / max(1, len(events)), 3),
                    "scope_mismatch_count": scope_mismatches,
                    "max_minutes_without_novel_observation": round(max_idle_minutes, 2),
                    "http_5xx_count": errors_count},
        "evidence_matrix": rows,
        "repeated_signatures_at_least_three": repeated_signatures[:25],
        "issues": sorted(issues),
        "usage": usage_summary,
        "review_required": bool(issues),
        "warnings": warning,
    }
