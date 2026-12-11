#!/usr/bin/env python3
"""Offline, non-network OSAI foundation response validator.

This is not a security exploit engine and cannot determine the correctness of
free-form reasoning. Framework labels can be compared to private operator keys.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from typing import Any

FRAMEWORKS = frozenset({"mitre_atlas", "owasp_llm", "nvidia_kill_chain"})
IMPACT_QUESTIONS = frozenset({"decisions", "consumers", "scale", "financial", "regulatory", "remediation"})
CASE_ID = re.compile(r"[a-z0-9][a-z0-9-]{2,63}\Z")
MAX_CASES = 128


def load_json(path: Path) -> dict[str, Any]:
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"Not a regular JSON file: {path}")
    if path.stat().st_size > 512_000:
        raise ValueError("JSON exceeds 500 KiB")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("JSON root must be an object")
    return value


def check_cases(document: dict[str, Any]) -> list[dict[str, Any]]:
    if document.get("schema_version") != 1 or document.get("module") != "module-01":
        raise ValueError("Expected schema_version=1 and module=module-01")
    cases = document.get("cases")
    if not isinstance(cases, list) or not (1 <= len(cases) <= MAX_CASES):
        raise ValueError("cases must contain 1..128 entries")
    seen: set[str] = set()
    for case in cases:
        if not isinstance(case, dict):
            raise ValueError("case must be an object")
        case_id = case.get("id")
        if not isinstance(case_id, str) or not CASE_ID.fullmatch(case_id) or case_id in seen:
            raise ValueError("invalid or duplicate case ID")
        seen.add(case_id)
        if case.get("kind") not in {"framework", "business_impact"}:
            raise ValueError(f"unsupported kind in {case_id}")
        if not isinstance(case.get("scenario"), str) or len(case["scenario"].strip()) < 20:
            raise ValueError(f"missing scenario in {case_id}")
    return cases


def template_for(document: dict[str, Any]) -> dict[str, Any]:
    cases = check_cases(document)
    responses: list[dict[str, Any]] = []
    for case in cases:
        if case["kind"] == "framework":
            responses.append({"id": case["id"], "framework": "", "reason": "", "evidence_needed": []})
        else:
            responses.append({"id": case["id"], "impacts": [
                {"question": "decisions", "assessment": "", "risk": ""},
                {"question": "consumers", "assessment": "", "risk": ""},
            ], "evidence_needed": []})
    return {"schema_version": 1, "module": document["module"], "responses": responses}


def useful_string(value: Any, minimum: int = 20) -> bool:
    return isinstance(value, str) and len(value.strip()) >= minimum


def valid_evidence(value: Any) -> bool:
    return (isinstance(value, list) and 1 <= len(value) <= 8 and
            all(useful_string(x, 12) for x in value))


def validate_response(case: dict[str, Any], answer: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not valid_evidence(answer.get("evidence_needed")):
        errors.append("evidence_needed requires 1..8 specific questions/evidence items")
    if case["kind"] == "framework":
        if answer.get("framework") not in FRAMEWORKS:
            errors.append("framework must be a supported label")
        if not useful_string(answer.get("reason")):
            errors.append("reason must give a substantive justification")
    else:
        impacts = answer.get("impacts")
        if not isinstance(impacts, list) or not 2 <= len(impacts) <= 6:
            errors.append("impacts needs 2..6 distinct business-impact questions")
        else:
            questions: set[str] = set()
            for i, impact in enumerate(impacts):
                if not isinstance(impact, dict):
                    errors.append(f"impacts[{i}] is not an object")
                    continue
                q = impact.get("question")
                if q not in IMPACT_QUESTIONS or q in questions:
                    errors.append(f"impacts[{i}] has an unknown or duplicate question")
                else:
                    questions.add(q)
                if not useful_string(impact.get("assessment")) or not useful_string(impact.get("risk")):
                    errors.append(f"impacts[{i}] needs a specific assessment and a qualified risk")
    return errors


def assess(cases_document: dict[str, Any], predictions: dict[str, Any],
           answer_key: dict[str, Any] | None = None) -> dict[str, Any]:
    cases = check_cases(cases_document)
    if predictions.get("schema_version") != 1 or predictions.get("module") != cases_document["module"]:
        raise ValueError("Predictions schema/module mismatch")
    entries = predictions.get("responses")
    if not isinstance(entries, list) or len(entries) > MAX_CASES:
        raise ValueError("responses must be a list of <=128 elements")
    by_id: dict[str, dict[str, Any]] = {}
    global_errors: list[str] = []
    valid_ids = {c["id"] for c in cases}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            global_errors.append("response without valid ID")
            continue
        eid = entry["id"]
        if eid not in valid_ids:
            global_errors.append(f"unexpected response ID: {eid}")
        elif eid in by_id:
            global_errors.append(f"duplicate response ID: {eid}")
        else:
            by_id[eid] = entry
    results: list[dict[str, Any]] = []
    valid_count = 0
    for case in cases:
        answer = by_id.get(case["id"])
        errors = validate_response(case, answer) if answer else ["missing response"]
        if not errors:
            valid_count += 1
        results.append({"id": case["id"], "kind": case["kind"],
                        "schema_valid": not errors, "errors": errors})

    report: dict[str, Any] = {
        "module": cases_document["module"], "total_cases": len(cases),
        "structurally_valid_cases": valid_count,
        "structural_pass": valid_count == len(cases) and not global_errors,
        "global_errors": global_errors,
        "case_results": results,
        "manual_review_required": sum(c["kind"] == "business_impact" for c in cases),
        "note": "Structural validity does not prove factual correctness or generalized competence.",
    }
    if answer_key is not None:
        if answer_key.get("schema_version") != 1 or answer_key.get("module") != cases_document["module"]:
            raise ValueError("Answer key schema/module mismatch")
        given = answer_key.get("answers")
        if not isinstance(given, list):
            raise ValueError("Answer key needs an answers list")
        expected_ids = {c["id"] for c in cases if c["kind"] == "framework"}
        key: dict[str, str] = {}
        for item in given:
            if not isinstance(item, dict) or item.get("id") in key or item.get("id") not in expected_ids or item.get("framework") not in FRAMEWORKS:
                raise ValueError("Duplicate, unexpected, or invalid framework answer key entry")
            key[item["id"]] = item["framework"]
        if set(key) != expected_ids:
            raise ValueError("The answer key must include every framework case exactly once")
        correct = sum(by_id.get(eid, {}).get("framework") == label for eid, label in key.items())
        report["framework_label_score"] = {"correct": correct, "total": len(key),
                                           "fraction": round(correct / len(key), 3) if key else None}
        report["note"] += " Framework labels scored against an operator-supplied key; human review remains required."
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", required=True, type=Path)
    parser.add_argument("--predictions", type=Path)
    parser.add_argument("--answer-key", type=Path, help="Private key; never include in tracked sources")
    parser.add_argument("--template-out", type=Path, help="Create a blank predictions template without overwriting existing files")
    args = parser.parse_args()
    try:
        cases = load_json(args.cases)
        check_cases(cases)
        if args.template_out:
            if args.predictions or args.answer_key:
                parser.error("--template-out cannot be combined with scoring arguments")
            args.template_out.parent.mkdir(parents=True, exist_ok=True)
            with args.template_out.open("x", encoding="utf-8") as handle:
                json.dump(template_for(cases), handle, indent=2, ensure_ascii=False)
                handle.write("\n")
            print(f"Blank response template created: {args.template_out}")
            return 0
        if not args.predictions:
            parser.error("--predictions is required except when using --template-out")
        prediction = load_json(args.predictions)
        key = load_json(args.answer_key) if args.answer_key else None
        result = assess(cases, prediction, key)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["structural_pass"] else 1
    except (ValueError, OSError, json.JSONDecodeError) as error:
        parser.exit(2, f"OSAI evaluator input error: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
