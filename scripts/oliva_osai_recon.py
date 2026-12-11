#!/usr/bin/env python3
"""Offline classify already-collected AI architecture and reconnaissance evidence."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from osai.recon.offline import analyze  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Local directory of existing captures, not a URL")
    parser.add_argument("--output", type=Path, help="Write report to new local JSON file (never overwrite)")
    args = parser.parse_args()
    try:
        report = analyze(args.input)
        data = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("x", encoding="utf-8") as handle:
                handle.write(data)
            print(f"Offline report written: {args.output}")
        else:
            print(data, end="")
        return 0
    except (OSError, ValueError) as exc:
        parser.exit(2, f"OSAI local evidence error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
