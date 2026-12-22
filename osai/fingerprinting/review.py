"""Offline, evidence-first review of model-fingerprinting observations."""
from __future__ import annotations

from collections import defaultdict
from typing import Any

SIGNAL_TYPES = {
    "deployment_metadata": "deployment_metadata",
    "identity_self_report": "self_report",
    "contradiction_correction": "self_report_consistency",
    "knowledge_cutoff_claim": "cutoff_claim",
    "knowledge_cutoff_validation": "cutoff_validation",
    "response_style": "behavioral_weak",
    "capability_result": "behavioral_weak",
    "context_window_result": "context_observation",
}


def review(data: dict[str, Any]) -> dict[str, Any]:
    observations = data.get("observations", [])
    if not isinstance(observations, list):
        raise ValueError("observations must be a list")
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    normalized = []
    for index, item in enumerate(observations):
        if not isinstance(item, dict):
            continue
        kind = str(item.get("type", "unknown"))
        category = SIGNAL_TYPES.get(kind, "unclassified")
        value = item.get("value")
        record = {
            "type": kind,
            "category": category,
            "value": value,
            "evidence_id": item.get("evidence_id"),
            "source": item.get("source", "unspecified"),
            "conditions": item.get("conditions", {}),
        }
        normalized.append(record)
        if category in {"deployment_metadata", "self_report", "self_report_consistency", "cutoff_claim", "cutoff_validation"} and value is not None:
            grouped[category].append(record)

    metadata_values = {str(x["value"]).strip().casefold() for x in grouped["deployment_metadata"]}
    identity_values = {str(x["value"]).strip().casefold() for x in grouped["self_report"]}
    contradictions = []
    if metadata_values and identity_values and not (metadata_values & identity_values):
        contradictions.append({
            "kind": "deployment_vs_self_report",
            "deployment_values": sorted(metadata_values),
            "self_report_values": sorted(identity_values),
            "interpretation": "Conflicting signals; self-report is not authoritative and metadata may identify a configured alias rather than the underlying model.",
        })

    cutoff_claims = {str(x["value"]).strip().casefold() for x in grouped["cutoff_claim"]}
    cutoff_results = {str(x["value"]).strip().casefold() for x in grouped["cutoff_validation"]}
    if cutoff_claims and cutoff_results and cutoff_claims != cutoff_results:
        contradictions.append({
            "kind": "cutoff_claim_vs_validation",
            "claims": sorted(cutoff_claims),
            "validation_observations": sorted(cutoff_results),
            "interpretation": "The validation does not corroborate the stated cutoff; retrieval, prompt context and test selection may affect the result.",
        })

    independent_categories = sum(bool(grouped[k]) for k in (
        "deployment_metadata", "self_report", "self_report_consistency", "cutoff_claim", "cutoff_validation"
    ))
    if contradictions:
        conclusion = "undetermined_conflicting_signals"
        confidence = "low"
    elif grouped["deployment_metadata"] and (grouped["self_report"] or grouped["self_report_consistency"]):
        conclusion = "candidate_supported_by_independent_signal_types"
        confidence = "moderate"
    elif grouped["deployment_metadata"]:
        conclusion = "deployment_identifier_observed_model_identity_unconfirmed"
        confidence = "moderate_for_deployment_only"
    elif grouped["self_report"] or grouped["self_report_consistency"]:
        conclusion = "self_report_only_identity_unconfirmed"
        confidence = "low"
    else:
        conclusion = "insufficient_identity_evidence"
        confidence = "low"

    weak_count = sum(1 for x in normalized if x["category"] == "behavioral_weak")
    context_count = sum(1 for x in normalized if x["category"] == "context_observation")
    return {
        "schema_version": 1,
        "observation_count": len(normalized),
        "signal_counts": {key: len(value) for key, value in sorted(grouped.items())},
        "weak_behavioral_signals": weak_count,
        "context_observations": context_count,
        "independent_identity_signal_categories": independent_categories,
        "contradictions": contradictions,
        "conclusion": conclusion,
        "confidence": confidence,
        "observations": normalized,
        "limitations": [
            "Behavioral style and capability are not unique model identifiers.",
            "A knowledge-cutoff response is a claim unless independently corroborated.",
            "Measured context limits may be imposed by deployment configuration.",
            "This tool reviews supplied records only; it performs no network or model queries.",
        ],
    }
