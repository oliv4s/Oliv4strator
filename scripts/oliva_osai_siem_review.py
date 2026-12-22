#!/usr/bin/env python3
"""Review a local SIEM JSON export for telemetry and detection coverage."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from osai.detection.review import load, review

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', required=True, type=Path)
    p.add_argument('--output', type=Path)
    args = p.parse_args()
    try:
        result = review(load(args.input))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        p.error(str(exc))
    rendered = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output:
        if args.output.exists() or args.output.is_symlink():
            p.error('Output must be a new file')
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + '\n', encoding='utf-8')
        print(f"SIEM review: {result['events_reviewed']} events; report saved.")
    else:
        print(rendered)
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
