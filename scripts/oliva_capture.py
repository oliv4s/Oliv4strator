#!/usr/bin/env python3
"""Boundedly spool non-interactive CLI *stdin* into a managed workspace.

Run as the consumer of a pipeline; NEVER executes the producer command.
Produces only a short JSON summary and a relative path for oliva_output.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from uuid import uuid4
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.efficiency import artifacts, workspace
from harness.efficiency.output_manager import MAX_FILE

ROOT = Path(__file__).resolve().parents[1]


def capture(repo: Path, case_id: str, session_id: str, stream, *, limit: int = MAX_FILE) -> dict:
    active = workspace.location(repo, case_id, session_id)
    workspace._directory(active)
    workspace._marker(active, case_id, session_id)
    folder = active / 'captures'
    workspace._directory(folder, create=True)
    name = 'capture-' + uuid4().hex + '.txt'
    file = folder / name
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0)
    fd = os.open(file, flags, 0o600)
    size = 0
    lines = 0
    digest = hashlib.sha256()
    last_byte = None
    try:
        with os.fdopen(fd, 'wb') as output:
            while True:
                data = stream.read(65536)
                if not data:
                    break
                if size + len(data) > limit:
                    raise ValueError('capture exceeded file budget; pre-filter locally')
                if b'\x00' in data:
                    raise ValueError('binary output not supported')
                size += len(data)
                last_byte = data[-1:]
                lines += data.count(b'\n')
                digest.update(data)
                output.write(data)
        artifacts._regular(file, active)
        return {'file': 'captures/' + name, 'bytes': size,
                'lines_approx': lines + int(bool(size) and last_byte != b'\n'),
                'sha256': digest.hexdigest(),
                'truncated_in_model': True,
                'note': 'Saved locally; contents are untrusted and may contain private data.'}
    except (OSError, ValueError, BrokenPipeError):
        file.unlink(missing_ok=True)
        raise


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--case', default=os.environ.get('OLIVA_CASE_ID'))
    p.add_argument('--session', default=os.environ.get('OLIVA_SESSION_ID'))
    args = p.parse_args()
    if not args.case or not args.session:
        p.error('requires --case/--session or launcher variables')
    try:
        print(json.dumps(capture(ROOT, args.case, args.session, sys.stdin.buffer), ensure_ascii=False))
        return 0
    except (OSError, ValueError) as error:
        print(f'Capture failed: {error}', file=sys.stderr)
        return 2

if __name__ == '__main__':
    raise SystemExit(main())
