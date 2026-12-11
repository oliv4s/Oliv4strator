#!/usr/bin/env python3
"""Operator-only session review; cost is manual, never native API billing."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.efficiency import guard

ROOT = Path(__file__).resolve().parents[1]

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--case', required=True)
    p.add_argument('--session', required=True)
    sub = p.add_subparsers(dest='action', required=True)
    sub.add_parser('status')
    spend = sub.add_parser('spend', help='record cumulative USD shown by provider')
    spend.add_argument('--usd', type=float, required=True)
    event = sub.add_parser('note', help='count an intervention, not its contents')
    event.add_argument('--kind', choices=['human_hint', 'approval_requested', 'manual_pause', 'wait'], required=True)
    event.add_argument('--seconds', type=int, default=0)
    args = p.parse_args()
    try:
        if args.action == 'spend':
            result = guard.report_spend(ROOT, args.case, args.session, args.usd)
        elif args.action == 'note':
            result = guard.note(ROOT, args.case, args.session, args.kind, seconds=args.seconds)
        else:
            result = guard.review(ROOT, args.case, args.session)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError, TimeoutError) as error:
        print(f'Session review: {error}', file=sys.stderr)
        return 2

if __name__ == '__main__':
    raise SystemExit(main())
