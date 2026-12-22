"""Offline review of SIEM telemetry and detection coverage.

Defensive validation only. Does not generate evasion variants or stealth advice.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any

MAX_BYTES = 2_000_000
MAX_EVENTS = 10_000
KNOWN_FIELDS = {"@timestamp", "timestamp", "event.action", "event.category", "source.ip",
                "destination.ip", "url.path", "http.request.method", "http.response.status_code",
                "user.id", "session.id", "ai.query.category", "ai.model", "ai.sources_count",
                "rule.id", "rule.name", "event.severity", "event.outcome"}


def load(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Expected a regular local SIEM export")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("SIEM export exceeds 2 MiB")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("events"), list):
        raise ValueError("Expected {events: [...]}")
    if len(data["events"]) > MAX_EVENTS or not all(isinstance(x, dict) for x in data["events"]):
        raise ValueError("Invalid or oversized event list")
    return data


def review(data: dict[str, Any]) -> dict[str, Any]:
    events = data["events"]
    observed = set()
    rules = {}
    for event in events:
        observed.update(k for k in event if k in KNOWN_FIELDS)
        rid = event.get("rule.id") or event.get("rule.name")
        if rid:
            rules[str(rid)] = rules.get(str(rid), 0) + 1
    categories = {}
    for event in events:
        category = str(event.get("ai.query.category", event.get("event.category", "unknown")))
        categories[category] = categories.get(category, 0) + 1
    return {
        "events_reviewed": len(events),
        "observed_fields": sorted(observed),
        "missing_recommended_fields": sorted({"@timestamp", "source.ip", "user.id", "session.id",
            "event.action", "event.outcome", "rule.id", "destination.ip"} - observed),
        "alert_rule_counts": rules,
        "event_categories": categories,
        "limitations": [
            "This is an offline telemetry completeness review, not a live SIEM query.",
            "Absence of an alert in this export does not prove absence of detection elsewhere.",
            "No query rewriting, alert avoidance or evasion recommendations are generated.",
        ],
    }
