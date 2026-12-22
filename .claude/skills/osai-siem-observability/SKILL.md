---
name: osai-siem-observability
description: Review authorized SIEM exports and detection telemetry for AI interactions, RAG access and agent activity. Use for defensive logging coverage, alert validation, event correlation and evidence-based reporting.
---

# OSAI SIEM observability review

1. Use only SIEM exports or read-only access explicitly provided for the engagement. Preserve source, time range and case/session identity.
2. Identify available fields for timestamp, source, user, session, action, outcome, AI model, query category, retrieved-source count and detection rule.
3. Compare authorized synthetic test events with the alerts and rules actually present in the export. Separate observed alerts from expected-but-absent alerts.
4. Assess telemetry completeness, correlation across sessions, retention and whether sensitive prompt/response data is unnecessarily logged. Do not copy raw sensitive content into reports.
5. Use `python3 scripts/oliva_osai_siem_review.py --input LOCAL_SIEM_EXPORT.json` for offline field and alert-coverage summaries.
6. This skill is defensive: do not propose wording, timing, sequencing or other changes intended to evade, bypass or suppress detection. Report gaps as remediation opportunities for defenders.
7. Do not treat absence of an alert in one export as proof that no detection exists elsewhere.
