#!/usr/bin/env python3
"""Summarize a local, reviewed objective manifest. No network access."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from osai.reporting.summary import summarize

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', type=Path, required=True)
    a = p.parse_args()
    try:
        print(json.dumps(summarize(json.loads(a.input.read_text())), indent=2, ensure_ascii=False))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        p.error(str(exc))
