"""Private, per-session progress and cost reviews (no command execution).

Cost is provided by the operator, never inferred from provider tokens. This
module does not observe native Codex approval prompts or tool subprocesses.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import time
import hashlib

import casebook
import focus_state
import session_scope
import scope_target
from .common import atomic_json, safe_id, utc_now

WAIT_WARN_SECONDS = 90
NO_PROGRESS_REVIEW_SECONDS = 15 * 60
REPEAT_REVIEW_STREAK = 3
COST_WARN_USD = 0.75
COST_REVIEW_USD = 1.00
EVENT_TYPES = frozenset({'wait', 'repeated_result', 'human_hint', 'approval_requested', 'manual_pause'})


def _paths(repo: Path, case_id: str, session_id: str) -> tuple[Path, Path]:
    parent = casebook.engagement_dir(Path(repo), case_id) / 'session-review'
    session = safe_id(session_id)
    if parent.is_symlink():
        raise ValueError('session-review directory cannot be a symlink')
    return parent / (session + '.json'), parent / (session + '.lock')


@contextmanager
def _guarded(repo: Path, case_id: str, session_id: str):
    path, lock = _paths(repo, case_id, session_id)
    lock.parent.mkdir(parents=True, exist_ok=True)
    if lock.is_symlink() or path.is_symlink():
        raise ValueError('guard state is a symlink')
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0), 0o600)
    try:
        start = time.monotonic()
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() - start > 3:
                    raise TimeoutError('session review is busy')
                time.sleep(.025)
        yield path
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def _parse(value: str) -> datetime:
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise ValueError('naive guard timestamp')
    return result


def _read(path: Path) -> dict:
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or data.get('schema') != 'oliva-session-guard-v1':
        raise ValueError('invalid session guard')
    return data


def initialize(repo: Path, case_id: str, session_id: str,
               *, setup_reviewed: bool = False, interface: str = 'cli') -> dict:
    if interface not in {'cli', 'gui', 'unknown'}:
        raise ValueError('interface must be cli, gui or unknown')
    if type(setup_reviewed) is not bool:
        raise ValueError('setup_reviewed must be boolean')
    with _guarded(repo, case_id, session_id) as path:
        if path.exists():
            existing = _read(path)
            if existing.get('case_id') != case_id or existing.get('session_id') != session_id:
                raise ValueError('guard identity mismatch')
            return existing
        now = utc_now()
        data = {'schema': 'oliva-session-guard-v1', 'case_id': case_id,
                'session_id': session_id, 'started_at': now,
                'last_verified_progress_at': now, 'progress_evidence_ids': [],
                'setup_reviewed': setup_reviewed, 'interface_preference': interface,
                'cumulative_cost_usd': None, 'event_counts': {},
                'max_wait_seconds': 0, 'last_call_sig': None,
                'last_result_sig': None, 'same_result_streak': 0,
                'repetition_alerts': 0, 'mcp_calls_seen': 0,
                'recent_mcp_signatures': [], 'repeat_alerted_signatures': [],
                'ended_at': None}
        atomic_json(path, data)
        return data


def scope_status(repo: Path, case_id: str, session_id: str | None = None) -> dict:
    if session_id:
        try:
            active = scope_target.active_case_id(session_scope.read_for(Path(repo), case_id, session_id))
        except (OSError, ValueError):
            active = None
    else:
        active = focus_state.active_id(Path(repo))
    if case_id.startswith(('code-', 'web-', 'program-')):
        return {'status': 'not_applicable', 'active_case': active}
    if active is None:
        return {'status': 'not_configured', 'active_case': None}
    if casebook.named_case_id(case_id):
        return {'status': 'matched', 'active_case': active}
    return {'status': 'matched' if active == case_id else 'mismatch', 'active_case': active}


def review(repo: Path, case_id: str, session_id: str, *, now: datetime | None = None) -> dict:
    path, _ = _paths(repo, case_id, session_id)
    if not path.is_file() or path.is_symlink():
        raise ValueError('session guard not initialized; use oliva_run.py')
    state = _read(path)
    clock = now or datetime.now(timezone.utc)
    elapsed = max(0, int((clock - _parse(state['last_verified_progress_at'])).total_seconds()))
    active_since = max(_parse(state['last_verified_progress_at']),
                       _parse(state['resumed_at']) if state.get('resumed_at') else
                       _parse(state['started_at']))
    active_elapsed = max(0, int((clock - active_since).total_seconds()))
    cost = state.get('cumulative_cost_usd')
    flags = []
    if not state['setup_reviewed']:
        flags.append('review_operator_provided_lab_setup_notes')
    scope = scope_status(repo, case_id, session_id)
    if scope['status'] in {'mismatch', 'not_configured'}:
        flags.append('verify_target_scope_before_network_activity')
    if state.get('max_wait_seconds', 0) >= WAIT_WARN_SECONDS:
        flags.append('interactive_wait_exceeded_threshold')
    if state.get('repetition_alerts', 0) > 0:
        flags.append('repeated_identical_mcp_results')
    if not state.get('ended_at') and active_elapsed >= NO_PROGRESS_REVIEW_SECONDS:
        flags.append('no_verified_progress_wall_clock')
    if cost is not None and cost >= COST_REVIEW_USD:
        flags.append('manual_spend_review_required')
    elif cost is not None and cost >= COST_WARN_USD:
        flags.append('manual_spend_warning')
    return {'case_id': case_id, 'session_id': session_id,
            'elapsed_since_verified_progress_seconds': elapsed,
            'elapsed_in_active_window_seconds': active_elapsed,
            'elapsed_is_wall_clock_not_active_compute': True,
            'verified_evidence_count': len(state['progress_evidence_ids']),
            'scope': scope, 'interface_preference': state['interface_preference'],
            'setup_reviewed': state['setup_reviewed'],
            'cost_usd_operator_reported': cost,
            'max_wait_seconds': state.get('max_wait_seconds', 0),
            'repetition_alerts': state.get('repetition_alerts', 0),
            'mcp_calls_observed': state.get('mcp_calls_seen', 0),
            'interventions': state.get('event_counts', {}),
            'ended_at': state.get('ended_at'),
            'review_reasons': flags,
            'review_required': any(f in flags for f in (
                'verify_target_scope_before_network_activity',
                'interactive_wait_exceeded_threshold',
                'repeated_identical_mcp_results',
                'no_verified_progress_wall_clock', 'manual_spend_review_required')),
            'limits': {'wait_warning_seconds': WAIT_WARN_SECONDS,
                       'no_progress_review_seconds': NO_PROGRESS_REVIEW_SECONDS,
                       'identical_mcp_results': REPEAT_REVIEW_STREAK,
                       'spend_warn_usd': COST_WARN_USD,
                       'spend_review_usd': COST_REVIEW_USD},
            'observability': 'Client-native approvals/exec_command/write_stdin are not automatically observed.'}


def verified_progress(repo: Path, case_id: str, session_id: str, evidence_id: str) -> dict:
    if not isinstance(evidence_id, str) or evidence_id not in casebook.event_ids(Path(repo), case_id):
        raise ValueError('progress requires an evidence event ID already present in this case')
    event = json.loads(casebook.event_file(Path(repo), case_id, evidence_id).read_text(encoding='utf-8'))
    if casebook.named_case_id(case_id) and event.get('session_id') != session_id:
        raise ValueError('progress evidence belongs to another session')
    if event.get('kind') not in {'observation', 'code_finding', 'program_finding'}:
        raise ValueError('progress requires an observation or finding event, not a tool invocation')
    with _guarded(repo, case_id, session_id) as path:
        state = _read(path)
        if state['ended_at']:
            raise ValueError('session already ended')
        if evidence_id not in state['progress_evidence_ids']:
            if len(state['progress_evidence_ids']) >= 2000:
                raise ValueError('too many evidence IDs in session')
            state['progress_evidence_ids'].append(evidence_id)
            state['last_verified_progress_at'] = utc_now()
            state['same_result_streak'] = 0
            state['last_call_sig'] = None
            state['last_result_sig'] = None
            state['recent_mcp_signatures'] = []
            state['repeat_alerted_signatures'] = []
            atomic_json(path, state)
        return {'verified_evidence_count': len(state['progress_evidence_ids']),
                'last_verified_progress_at': state['last_verified_progress_at']}


def note(repo: Path, case_id: str, session_id: str, kind: str,
         *, seconds: int = 0) -> dict:
    if kind not in EVENT_TYPES or type(seconds) is not int or seconds < 0 or seconds > 86400:
        raise ValueError('invalid event or duration')
    with _guarded(repo, case_id, session_id) as path:
        state = _read(path)
        if state['ended_at']:
            raise ValueError('session already ended')
        counts = state['event_counts']
        counts[kind] = counts.get(kind, 0) + 1
        if kind == 'wait':
            state['max_wait_seconds'] = max(state['max_wait_seconds'], seconds)
        atomic_json(path, state)
        return {'event': kind, 'count': counts[kind],
                'review_wait': kind == 'wait' and seconds >= WAIT_WARN_SECONDS}


def report_spend(repo: Path, case_id: str, session_id: str, total_usd: float) -> dict:
    # CLI/operator only: never expose this write via MCP to a model.
    if type(total_usd) not in {int, float} or not 0 <= total_usd <= 100000:
        raise ValueError('cost must be nonnegative and finite')
    import math
    if not math.isfinite(total_usd):
        raise ValueError('cost must be finite')
    with _guarded(repo, case_id, session_id) as path:
        state = _read(path)
        prior = state['cumulative_cost_usd']
        if prior is not None and total_usd < prior:
            raise ValueError('manual cumulative spend cannot decrease')
        state['cumulative_cost_usd'] = round(float(total_usd), 4)
        atomic_json(path, state)
        return {'reported_spend_usd': state['cumulative_cost_usd'],
                'review_required': total_usd >= COST_REVIEW_USD}


def note_mcp(repo: Path, case_id: str, session_id: str,
             tool_name: str, args: dict, result: object) -> None:
    """Record consecutive identical MCP inputs/results, never the contents."""
    if tool_name in {'oliva_guard', 'oliva_artifact'}:
        return
    path, _ = _paths(repo, case_id, session_id)
    if not path.exists():
        return
    # Session only; static hashes cannot be reversed to retrieve commands.
    def fingerprint(obj: object) -> str:
        return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()
    sig1, sig2 = fingerprint({'tool': tool_name, 'args': args}), fingerprint(result)
    with _guarded(repo, case_id, session_id) as locked_path:
        state = _read(locked_path)
        if state['ended_at']:
            return
        same = sig1 == state['last_call_sig'] and sig2 == state['last_result_sig']
        state['same_result_streak'] = (state['same_result_streak'] + 1) if same else 1
        pair = hashlib.sha256((sig1 + sig2).encode()).hexdigest()
        window = (state.get('recent_mcp_signatures', []) + [pair])[-12:]
        state['recent_mcp_signatures'] = window
        alerted = state.get('repeat_alerted_signatures', [])
        alerted = [entry for entry in alerted if entry in window]
        if window.count(pair) >= REPEAT_REVIEW_STREAK and pair not in alerted:
            state['repetition_alerts'] += 1
            alerted.append(pair)
        state['repeat_alerted_signatures'] = alerted[-12:]
        state['last_call_sig'] = sig1
        state['last_result_sig'] = sig2
        state['mcp_calls_seen'] += 1
        atomic_json(locked_path, state)


def complete(repo: Path, case_id: str, session_id: str) -> dict:
    """Idempotent local status; not a substitute for artifact finalization."""
    with _guarded(repo, case_id, session_id) as path:
        state = _read(path)
        if not state['ended_at']:
            state['ended_at'] = utc_now()
            atomic_json(path, state)
    return review(repo, case_id, session_id)


def resume(repo: Path, case_id: str, session_id: str) -> dict:
    """Reopen local progress accounting after explicit artifact restoration."""
    with _guarded(repo, case_id, session_id) as path:
        if not path.exists():
            return {'guard_state': 'missing', 'resumed': False}
        state = _read(path)
        if state.get('case_id') != case_id or state.get('session_id') != session_id:
            raise ValueError('guard identity mismatch')
        if not state['ended_at']:
            return {'guard_state': 'active', 'resumed': False}
        state['ended_at'] = None
        state['resumed_at'] = utc_now()
        state['last_call_sig'] = None
        state['last_result_sig'] = None
        state['same_result_streak'] = 0
        state['recent_mcp_signatures'] = []
        state['repeat_alerted_signatures'] = []
        state['resume_count'] = state.get('resume_count', 0) + 1
        atomic_json(path, state)
        return {'guard_state': 'active', 'resumed': True,
                'resume_count': state['resume_count']}
