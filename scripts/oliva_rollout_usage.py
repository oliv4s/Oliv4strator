#!/usr/bin/env python3
"""Read provider counters from one explicitly selected Codex rollout, offline.

Outputs no messages, reasoning, tool arguments or results. Cumulative thread
counters may include earlier turns and are not per-launcher-session billing.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.efficiency.telemetry import analyze


def summarize(path: Path, expected_thread: str | None = None) -> dict:
    thread_id = None
    latest = None
    previous = None
    counter_reset = False
    snapshots = 0
    with path.open(encoding='utf-8') as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                raise ValueError(f'Invalid JSON at line {number}; use a complete rollout') from None
            if not isinstance(row, dict) or not isinstance(row.get('payload'), dict):
                continue
            payload = row['payload']
            candidate_id = None
            counts = None
            source = None
            if row.get('type') == 'session_meta':
                candidate_id = payload.get('id')
            elif row.get('type') == 'token_usage_record':
                candidate_id = payload.get('thread_id')
                counts = payload.get('thread_token_usage')
                source = 'token_usage_record.thread_token_usage'
            elif row.get('type') == 'event_msg' and payload.get('type') == 'token_count':
                info = payload.get('info')
                if isinstance(info, dict):
                    counts = info.get('total_token_usage')
                    source = 'event_msg.token_count.total_token_usage'
            if candidate_id is not None:
                if not isinstance(candidate_id, str) or not candidate_id:
                    raise ValueError('Invalid Codex thread identity')
                if thread_id is not None and candidate_id != thread_id:
                    raise ValueError('Rollout contains counters from different Codex threads')
                thread_id = candidate_id
            if counts is None:
                continue
            if not isinstance(counts, dict):
                raise ValueError('Provider counters must be an object')
            for key in ('input_tokens', 'output_tokens', 'total_tokens'):
                if type(counts.get(key)) is not int or counts[key] < 0:
                    raise ValueError('Missing or invalid cumulative provider counter')
            for key in ('cached_input_tokens', 'cache_write_input_tokens', 'reasoning_output_tokens'):
                if key in counts and (type(counts[key]) is not int or counts[key] < 0):
                    raise ValueError('Invalid optional provider counter')
            metrics = {'usage': {'reported_cumulative': counts}}
            tokens = analyze(metrics)['tokens']
            if previous is not None and any(counts[key] < previous[key]
                    for key in ('input_tokens', 'output_tokens', 'total_tokens')):
                counter_reset = True
            previous = {key: counts[key] for key in ('input_tokens', 'output_tokens', 'total_tokens')}
            latest = {'tokens': tokens, 'counter_source': source,
                      'counter_timestamp': row.get('timestamp'),
                      'cache_write_input_tokens': counts.get('cache_write_input_tokens'),
                      'reasoning_output_tokens': counts.get('reasoning_output_tokens')}
            snapshots += 1
    if expected_thread is not None and thread_id != expected_thread:
        raise ValueError('Rollout does not match the expected Codex thread')
    return {'schema': 'oliva-rollout-usage-v1', 'available': latest is not None,
            'thread_id': thread_id, 'snapshot': True,
            'counter_scope': 'latest_counter_after_reset' if counter_reset else 'codex_thread',
            'counter_reset_observed': counter_reset, 'counter_records': snapshots,
            **(latest or {'tokens': None}), 'launcher_session_tokens': None, 'cost_usd': None,
            'limitations': [
                'Latest provider cumulative counters only; records are not summed.',
                'A resumed Codex thread can include earlier turns or launcher runs.',
                'This is a counter snapshot, not a claim that the client thread is closed.',
                'Cached input is already included in input; cache-write counts are not added again.',
                'These counters do not establish invoice cost or task completion.',
            ]}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--expected-thread', help='Reject a rollout from another Codex thread')
    args = parser.parse_args(argv)
    try:
        print(json.dumps(summarize(args.input, args.expected_thread), indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError) as error:
        print(f'Cannot read rollout counters: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
