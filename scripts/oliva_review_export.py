#!/usr/bin/env python3
"""Offline review of a redacted export ZIP, preserving per-session boundaries."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.efficiency.export_review import analyze_zip


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('export', type=Path)
    args = p.parse_args()
    try:
        print(json.dumps(analyze_zip(args.export), indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, KeyError) as error:
        print(f'Cannot review export: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
