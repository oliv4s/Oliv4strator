#!/usr/bin/env python3
"""Start a local Codex or Claude session with a managed, isolated scratch folder.

This wrapper never performs external actions by itself. Finalization is an
explicit terminal step in the agent workflow via the oliva_artifact MCP tool.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from harness.efficiency import artifacts, autonomous, guard
import casebook
import session_scope


# CLI forwarding is limited to the operator's explicit allowlist. The launcher
# owns the session scope; Codex interprets forwarded client flags.
# None indicates a standalone flag; tuples enumerate allowed values; "text"
# means a non-empty, non-option argument validated further by the client.
SAFE_CLIENT_FLAGS = {
    'codex': {
        '--model': 'text', '-m': 'text',
        '--no-alt-screen': None,
        '--no-daemon': None,
        '--effort': ('low', 'medium', 'high', 'xhigh'),
	'--yolo': None,
        '--strict-config': None,
        '--search': None,
        '--sandbox': ('read-only', 'workspace-write'),
        '--ask-for-approval': ('on-request',),
    },
    'claude': {
        '--model': 'text',
        '--effort': ('low', 'medium', 'high'),
        '--verbose': None,
        '--no-session-persistence': None,
        '--permission-mode': ('default', 'plan'),
    },
}


def split_cli_args(argv: list[str]) -> tuple[list[str], list[str]]:
    """Use `--` to separate Oliva's options from native client options."""
    if '--' not in argv:
        return argv, []
    index = argv.index('--')
    return argv[:index], argv[index + 1:]


def safe_client_args(client: str, extras: list[str]) -> list[str]:
    """Validate opt-in client CLI options; never invoke a shell."""
    allowed = SAFE_CLIENT_FLAGS[client]
    result: list[str] = []
    i = 0
    while i < len(extras):
        token = extras[i]
        flag, equals, attached = token.partition('=')
        if flag not in allowed:
            raise ValueError(
                f'Client option {flag!r} is not permitted by Oliva. '
                'Only explicitly listed client flags are forwarded.'
            )
        spec = allowed[flag]
        if spec is None:
            if equals:
                raise ValueError(f'Option {flag} does not accept a value')
            result.append(token)
        else:
            if equals:
                value = attached
            else:
                i += 1
                if i >= len(extras):
                    raise ValueError(f'Missing value for {flag}')
                value = extras[i]
            if not value or value.startswith('-') or '\x00' in value:
                raise ValueError(f'Invalid value for {flag}')
            if isinstance(spec, tuple) and value not in spec:
                raise ValueError(f'Unsupported value for {flag}: {value!r}')
            result.extend([flag, value])
        i += 1
    return result


def client_command(client: str, profile: str | None, extras: list[str]) -> list[str]:
    result = [client]
    if profile:
        result.extend(['--profile', profile])
    return result + safe_client_args(client, extras)


def session_client_command(client: str, profile: str | None, extras: list[str]) -> list[str]:
    """Keep a Codex run inside the launcher process so MCP inherits this session."""
    command = client_command(client, profile, extras)
    if client == 'codex' and '--no-daemon' not in command:
        command.append('--no-daemon')
    return command


def report_local_session(repo: Path, case_id: str, session_id: str) -> None:
    """Report local artifact state on client exit; never finalize automatically."""
    try:
        state = artifacts.status(repo, case_id, session_id)
        print(f'Oliva workspace: {state["state"]} | case={case_id} | session={session_id}',
              file=sys.stderr)
        if state['state'] == 'active':
            print('Workspace retained: task may be incomplete. Review before finalization.',
                  file=sys.stderr)
        elif state['state'] == 'finalized':
            print(f'Artifacts: retained={state.get("retained", 0)} '
                  f'discarded={state.get("discarded", 0)} '
                  f'quarantined={state.get("quarantined", 0)}', file=sys.stderr)
    except (OSError, ValueError, KeyError) as error:
        print(f'Oliva workspace status unavailable: {error}', file=sys.stderr)


def _soft_watch(repo: Path, case_id: str, session_id: str, stop: threading.Event) -> None:
    """Advisory only: cannot inspect or terminate Codex-native subprocesses."""
    last_warning = 0.0
    while not stop.wait(60):
        try:
            status = guard.review(repo, case_id, session_id)
        except (OSError, ValueError, TimeoutError, KeyError):
            continue
        if 'no_verified_progress_wall_clock' in status['review_reasons']:
            now = time.monotonic()
            if now - last_warning >= 15 * 60:
                print('[Oliva guard] 15+ minutes without a verified new evidence ID '
                      '(wall clock only). Review progress and pending client prompts; '
                      'native commands are not interrupted.', file=sys.stderr, flush=True)
                last_warning = now


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', required=True, dest='case_id')
    parser.add_argument('--client', choices=['codex', 'claude'], default='codex')
    parser.add_argument('--session', dest='session_id')
    parser.add_argument('--profile', help='Client profile; currently used by Codex')
    parser.add_argument('--exec', action='store_true', dest='exec_mode',
                        help='Run bounded Codex turns until the goal ledger is resolved')
    parser.add_argument('--task-file', type=Path, help='UTF-8 task text for --exec, passed on stdin')
    parser.add_argument('--current-run-only', action='store_true',
                        help='Filter MCP telemetry to this execution window')
    parser.add_argument('--max-turns', type=int, default=3,
                        help='Maximum client turns with --exec (default: 3)')
    parser.add_argument('--setup-reviewed', action='store_true',
                        help='Operator has read the lab introduction and supplied prerequisites')
    parser.add_argument('--interface-preference', choices=['cli', 'gui', 'unknown'], default='cli')
    parser.epilog = (
        'Additional allowlisted client flags go after --, for example: '
        '-- --model MODEL --no-alt-screen. Options that bypass approvals '
        'or sandboxing require an explicit entry in SAFE_CLIENT_FLAGS.'
    )
    oliva_args, client_extras = split_cli_args(sys.argv[1:] if argv is None else argv)
    args = parser.parse_args(oliva_args)
    try:
        client_argv = session_client_command(args.client, args.profile, client_extras)
    except ValueError as exc:
        parser.error(str(exc))
    if args.client != 'codex' and args.profile:
        parser.error('--profile is only available for codex')
    if not args.exec_mode and args.client == 'codex' and '--effort' in client_argv:
        parser.error('--effort requires --exec in this launcher')
    if args.exec_mode and args.client != 'codex':
        parser.error('--exec currently requires --client codex')
    if args.exec_mode != (args.task_file is not None):
        parser.error('--exec and --task-file must be used together')
    if args.max_turns < 1:
        parser.error('--max-turns must be positive')
    task_text = None
    if args.task_file is not None:
        try:
            task_text = args.task_file.read_text(encoding='utf-8')
        except (OSError, UnicodeError) as exc:
            parser.error(str(exc))
        if not task_text.strip():
            parser.error('--task-file cannot be empty')
    session = args.session_id or 'run-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    try:
        casebook.canonical_case_id(args.case_id)
        session_scope.path_for(ROOT, args.case_id, session)
    except ValueError as exc:
        parser.error(str(exc))
    state = artifacts.prepare(ROOT, args.case_id, session)
    scope_state = session_scope.initialize(ROOT, args.case_id, session)
    guard.initialize(ROOT, args.case_id, session, setup_reviewed=args.setup_reviewed,
                     interface=args.interface_preference)
    preflight = guard.review(ROOT, args.case_id, session)
    env = os.environ.copy()
    env.update({'TMPDIR': state['workspace'], 'TMP': state['workspace'],
                'TEMP': state['workspace'], 'OLIVA_CASE_ID': args.case_id,
                'OLIVA_SESSION_ID': session, 'OLIVA_WORKSPACE': state['workspace']})
    env.pop('OLIVA_EVIDENCE_SINCE', None)
    if args.current_run_only:
        env['OLIVA_EVIDENCE_SINCE'] = datetime.now(timezone.utc).isoformat()
    print(f'Oliva session: {session} | workspace: {state["workspace"]}', flush=True)
    print('At task completion the agent should call oliva_artifact(action=finalize).', flush=True)
    print('Oliva session scope: ' + ('initialized' if scope_state.get('created') else 'reused') +
          ' | target=' + str(scope_state.get('scope', {}).get('target_ip') or scope_state.get('scope', {}).get('target_url') or 'not configured'), flush=True)
    print('Oliva preflight: scope=' + preflight['scope']['status'] +
          ' | lab setup reviewed=' + str(preflight['setup_reviewed']) +
          ' | interface=' + preflight['interface_preference'], flush=True)
    if preflight['review_reasons']:
        print('Before target activity, review: ' + ', '.join(preflight['review_reasons']), flush=True)
    stop_watch = threading.Event()
    monitor = threading.Thread(target=_soft_watch, args=(ROOT, args.case_id, session, stop_watch),
                               name='oliva-review', daemon=True)
    monitor.start()
    try:
        if args.exec_mode:
            return autonomous.run(ROOT, args.case_id, session, client_argv,
                                  task_text, env, args.max_turns)
        return subprocess.call(client_argv, cwd=ROOT, env=env)
    except FileNotFoundError:
        print(f'Missing executable: {args.client}', file=sys.stderr)
        return 127
    except (OSError, ValueError) as error:
        print(f'Oliva client run failed: {error}', file=sys.stderr)
        return 1
    finally:
        stop_watch.set()
        monitor.join(timeout=2)
        report_local_session(ROOT, args.case_id, session)
        try:
            review = guard.review(ROOT, args.case_id, session)
            print('Oliva session review: ' + ', '.join(review['review_reasons'])
                  if review['review_reasons'] else 'Oliva session review: no current flags',
                  file=sys.stderr)
        except (OSError, ValueError, KeyError, TimeoutError):
            pass
    # Never finalize on Ctrl-C/crash/normal process exit: explicit task-end
    # verification is required. Scratch remains intact for resumption.


if __name__ == '__main__':
    raise SystemExit(main())
