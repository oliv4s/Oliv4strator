#!/usr/bin/env python3
"""Audit previously captured HTTP evidence, scope, repetition and budgets offline."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from osai.recon.review import load_capture, review  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True, help="Existing local capture JSON; never a URL")
    p.add_argument("--case", default=os.environ.get("OLIVA_CASE_ID"), required=False,
                   help="Expected case ID; default OLIVA_CASE_ID")
    p.add_argument("--session", default=os.environ.get("OLIVA_SESSION_ID"), required=False,
                   help="Expected session ID; default OLIVA_SESSION_ID")
    p.add_argument("--output", type=Path, help="Create a new JSON report without overwriting")
    p.add_argument("--json", action="store_true", help="Print complete JSON, including the HTTP evidence matrix")
    args = p.parse_args()
    if not args.case or not args.session:
        p.error("Both --case and --session are required (or set launcher environment variables)")
    try:
        data = review(load_capture(args.input), expected_case=args.case, expected_session=args.session)
        encoded = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8") as handle:
                handle.write(encoded)
            print(f"Offline review saved: {args.output}")
        elif args.json:
            print(encoded, end="")
        else:
            b = data["budget"]
            m = data["metrics"]
            print(f"Offline OSAI review | {data['case_id']} / {data['session_id']}")
            print(f"Recorded {b['observed_requests']}/{b['declared_max_requests']} requests; "
                  f"{m['unique_method_paths']} method/path pairs; "
                  f"{m['duplicate_observation_count']} duplicates")
            print(f"Review required: {data['review_required']}; issues: "
                  f"{', '.join(data['issues']) if data['issues'] else 'none'}")
            print("Local capture only. No live budget or scope enforcement over native Codex/Claude tools.")
            print("Use --output FILE to retain the full matrix, or --json for explicit full output.")
    except (OSError, ValueError) as exc:
        p.exit(2, f"Invalid local capture: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
