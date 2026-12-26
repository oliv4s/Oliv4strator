"""Run bounded Codex turns against the same launcher-bound goal ledger."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess

import casebook
from . import artifacts, goals
from .common import atomic_json, utc_now


def thread_id_from(events: Path) -> str | None:
    with events.open(encoding='utf-8') as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if (isinstance(event, dict) and event.get('type') == 'thread.started'
                    and isinstance(event.get('thread_id'), str)):
                return event['thread_id']
    return None


def continuation_prompt(ledger: dict) -> str:
    unfinished = [
        {'id': row['goal_id'], 'objective': row['description'],
         'status': row['status'], 'goal_type': row.get('goal_type', 'practical'),
         'evidence_count': len(row.get('evidence_ids', [])),
         'assessment': row.get('note', '')}
        for row in ledger['goals'] if not goals.is_resolved(row)
    ]
    return (
        'Continue the original authorized task in this same case and session. '
        'The previous turn ended before the goal ledger was complete. '
        'Reassess the remaining objectives and the actual evidence against the requested result. '
        'Select and execute another permitted approach where one remains. '
        'For conceptual questions, provide the best-supported mechanism from learned knowledge '
        'and relevant skills, with live confirmation stated at its actual confidence. '
        'Record those as goal_type analysis with status answered and the substantive answer. '
        'Keep a practical result as practical and require linked evidence for verified. '
        'For practical objectives, use current-session observations and preserve their provenance. '
        'Respect the original scope, evidence restrictions, request budget and client approvals. '
        'A hard authorization, budget or connectivity limit must be reported accurately. '
        'Never claim completion merely to satisfy this continuation. '
        'If the ledger is empty, register the original numbered objectives first. '
        'Unfinished goals follow.\n' + json.dumps(unfinished, ensure_ascii=False)
    )


def run(repo: Path, case_id: str, session_id: str, client_argv: list[str],
        prompt: str, env: dict[str, str], max_turns: int) -> int:
    if max_turns < 1:
        raise ValueError('max_turns must be positive')
    session_dir = casebook.engagement_dir(repo, case_id) / 'sessions' / session_id
    session_dir.mkdir(parents=True, exist_ok=True)
    report_path = session_dir / 'autonomous-run.json'
    if report_path.exists() or report_path.is_symlink():
        raise ValueError('This session already has an autonomous run. Use a new launcher session.')
    report = {'case_id': case_id, 'session_id': session_id, 'started_at': utc_now(),
              'max_turns': max_turns, 'turns': [], 'state': 'running'}
    atomic_json(report_path, report)
    thread_id = None
    code = 2
    client_options = list(client_argv)
    exec_options = []
    if '--effort' in client_options:
        index = client_options.index('--effort')
        exec_options = client_options[index:index + 2]
        del client_options[index:index + 2]
    for number in range(1, max_turns + 1):
        events = session_dir / f'client-events-{number}.jsonl'
        final = session_dir / f'client-final-{number}.md'
        command = [*client_options, 'exec']
        if thread_id:
            command.extend(['resume', thread_id])
        else:
            command.extend(['--no-read-memories', '--no-subagents'])
        command.extend([*exec_options, '--json', '--output-last-message', str(final), '-'])
        print(f'Oliva autonomous turn {number}/{max_turns}', flush=True)
        fd = os.open(events, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as output:
            try:
                result = subprocess.run(command, cwd=repo, env=env, input=prompt,
                                        stdout=output, stderr=output, text=True, check=False)
            except OSError as error:
                report.update(state='client_start_error', error=str(error), updated_at=utc_now())
                atomic_json(report_path, report)
                raise
            except KeyboardInterrupt:
                report.update(state='interrupted', updated_at=utc_now())
                atomic_json(report_path, report)
                raise
        if final.is_file():
            final.chmod(0o600)
        if thread_id is None:
            thread_id = thread_id_from(events)
        ledger = goals.operate(repo, case_id, session_id, {'action': 'list'})
        report['turns'].append({'number': number, 'client_exit_code': result.returncode,
                                'thread_id': thread_id, 'counts': ledger['counts'],
                                'events': str(events), 'final_response': str(final)})
        report['updated_at'] = utc_now()
        if result.returncode:
            report['state'] = 'client_error'
            code = result.returncode
        elif ledger['goals'] and all(goals.is_resolved(row) for row in ledger['goals']):
            report['state'] = 'ledger_resolved'
            code = 0
        elif number == max_turns:
            report['state'] = 'turn_limit_reached'
        elif thread_id is None:
            report['state'] = 'missing_client_thread_id'
        atomic_json(report_path, report)
        if report['state'] != 'running':
            break
        if artifacts.status(repo, case_id, session_id)['state'] == 'finalized':
            artifacts.restore(repo, case_id, session_id)
        prompt = continuation_prompt(ledger)
    print(f'Oliva autonomous result {report["state"]} | report {report_path}', flush=True)
    return code
