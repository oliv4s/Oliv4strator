#!/usr/bin/env python3
"""Compact offline review of supplied model-fingerprinting observations."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from osai.fingerprinting.review import review  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Local JSON observations file")
    parser.add_argument("--output", help="Optional full JSON report path")
    args = parser.parse_args()
    source = Path(args.input).resolve()
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
        report = review(data)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    compact = {
        "observations": report["observation_count"],
        "conclusion": report["conclusion"],
        "confidence": report["confidence"],
        "contradictions": len(report["contradictions"]),
        "weak_behavioral_signals": report["weak_behavioral_signals"],
    }
    print(json.dumps(compact, indent=2))
    if args.output:
        destination = Path(args.output).resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"full_report={destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
