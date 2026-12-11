"""Review *redacted* Codex metrics/timelines, separately for each rollout.

Does not ingest commands, screenshots, flags or transcript content.
"""
from __future__ import annotations

from collections import Counter, defaultdict, deque
from datetime import datetime
import json
from pathlib import Path
import zipfile

from . import guard


def _dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def analyze(metrics: dict, timeline: list[dict], *, cost_usd: float | None = None) -> dict:
    if not isinstance(metrics, dict) or not isinstance(timeline, list):
        raise ValueError('metrics object and timeline array required')
    queues = defaultdict(deque)
    waits = []
    counts = Counter()
    characters = Counter()
    calls = 0
    orphan_results = 0
    worst_gaps = []
    previous_at = None
    for row in timeline:
        if not isinstance(row, dict) or not isinstance(row.get('tool'), str):
            continue
        at = _dt(row['at'])
        if previous_at and at >= previous_at:
            gap = (at - previous_at).total_seconds()
            if gap >= 300:
                worst_gaps.append((round(gap, 1), row.get('event')))
        previous_at = at
        tool = row['tool']
        if row.get('event') == 'tool_call':
            queues[tool].append(at)
            counts[tool] += 1
            calls += 1
        elif row.get('event') == 'tool_result':
            size = row.get('output_chars')
            if type(size) is int and size >= 0:
                characters[tool] += size
            if not queues[tool]:
                orphan_results += 1
                continue
            started = queues[tool].popleft()
            wait = (at - started).total_seconds()
            if wait >= guard.WAIT_WARN_SECONDS:
                waits.append({'tool': tool, 'seconds': round(wait, 1)})
    waits.sort(key=lambda x: x['seconds'], reverse=True)
    pending = sum(len(q) for q in queues.values())
    started_at = metrics.get('session', {}).get('started_at')
    duration = metrics.get('session', {}).get('duration_seconds')
    repeats = metrics.get('activity', {}).get('exact_argument_repeat_calls')
    compactions = metrics.get('activity', {}).get('compactions')
    if cost_usd is not None and (type(cost_usd) not in {int,float} or cost_usd < 0):
        raise ValueError('cost must be nonnegative')
    return {'session_id': metrics.get('session', {}).get('session_id'),
            'started_at': started_at, 'wall_clock_seconds': duration,
            'tool_calls': calls, 'tool_counts': dict(counts.most_common()),
            'compactions': compactions, 'exact_argument_repeats': repeats,
            'long_wait_count': len(waits), 'worst_tool_waits': waits[:10],
            'tool_wait_seconds_ge_threshold': round(sum(x['seconds'] for x in waits), 1),
            'largest_gaps_seconds': [s for s, _ in sorted(worst_gaps, reverse=True)[:5]],
            'pending_tool_calls': pending, 'orphan_results': orphan_results,
            'oliva_output_calls': counts['oliva_output'],
            'tool_output_characters': dict(characters.most_common(6)),
            'cost_usd_operator_reported': cost_usd,
            'review_reasons': (
                (['long_tool_waits'] if waits else []) +
                (['repeated_argument_calls'] if repeats and repeats >= guard.REPEAT_REVIEW_STREAK else []) +
                (['large_native_output'] if characters['exec_command'] + characters['write_stdin'] > 500000 else []) +
                (['spend_review'] if cost_usd is not None and cost_usd >= guard.COST_REVIEW_USD else [])),
            'notes': ['Times are wall-clock and may include idle periods or approvals.',
                      'Pairing uses FIFO per tool; concurrent calls may be mispaired.',
                      'Argument repeats do not establish lack of progress.',
                      'Only the operator can verify actual invoiced cost and outcome.']}


def analyze_zip(path: Path) -> list[dict]:
    reports = []
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        for name in sorted(names):
            if not name.endswith('/codex_metrics.json'):
                continue
            timeline_name = name.rsplit('/', 1)[0] + '/tool_timeline.json'
            if timeline_name not in names:
                continue
            for filename in (name, timeline_name):
                if archive.getinfo(filename).file_size > 32 * 1024 * 1024:
                    raise ValueError('oversized export member')
            reports.append(analyze(json.loads(archive.read(name)),
                                   json.loads(archive.read(timeline_name))))
    if not reports:
        raise ValueError('archive has no metrics+timeline pairs')
    return reports
