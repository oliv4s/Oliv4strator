"""Offline tests of explicitly permitted native client launch arguments."""
from __future__ import annotations
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import oliva_run


class ClientFlagTests(unittest.TestCase):
    def test_codex_passes_model_and_display_flags_after_delimiter(self):
        oliva, client = oliva_run.split_cli_args([
            '--case', 'code-0000000000000053', '--client', 'codex',
            '--profile', 'deepseek', '--', '--model', 'deepseek-flash', '--no-alt-screen',
        ])
        self.assertEqual(oliva[-2:], ['--profile', 'deepseek'])
        self.assertEqual(oliva_run.client_command('codex', 'deepseek', client), [
            'codex', '--profile', 'deepseek', '--model', 'deepseek-flash', '--no-alt-screen',
        ])

    def test_codex_accepts_search_and_restricted_sandbox(self):
        self.assertEqual(oliva_run.safe_client_args('codex', [
            '--search', '--sandbox=workspace-write', '--ask-for-approval', 'on-request',
        ]), ['--search', '--sandbox', 'workspace-write', '--ask-for-approval', 'on-request'])

    def test_codex_forwards_operator_enabled_yolo(self):
        self.assertEqual(oliva_run.client_command('codex', None, ['--yolo']),
                         ['codex', '--yolo'])

    def test_claude_options_are_separate_from_codex_profile(self):
        self.assertEqual(oliva_run.client_command('claude', None, [
            '--model=sonnet', '--effort', 'high', '--verbose',
        ]), ['claude', '--model', 'sonnet', '--effort', 'high', '--verbose'])

    def test_unlisted_approval_and_sandbox_bypasses_are_not_forwarded(self):
        banned = {
            'codex': [
                ['--dangerously-bypass-approvals-and-sandbox'],
                ['--sandbox', 'danger-full-access'], ['--ask-for-approval', 'never'],
                ['-c', 'approval_policy=never'],
            ],
            'claude': [
                ['--dangerously-skip-permissions'],
                ['--permission-mode', 'bypassPermissions'],
                ['--allowedTools', 'Bash(*)'],
                ['--settings', '{"permissions":{"defaultMode":"bypassPermissions"}}'],
            ],
        }
        for client, cases in banned.items():
            for opts in cases:
                with self.subTest(client=client, opts=opts), self.assertRaises(ValueError):
                    oliva_run.safe_client_args(client, opts)

    def test_arguments_cannot_hide_other_flags_as_values(self):
        for opts in [
            ['--model'], ['--model', '--yolo'], ['--model='],
            ['--no-alt-screen=true'], ['--model', '-c'],
        ]:
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                oliva_run.safe_client_args('codex', opts)

    def test_client_flags_never_form_a_shell_command(self):
        argv = oliva_run.client_command('codex', 'deepseek', ['--model', 'safe-model'])
        self.assertIsInstance(argv, list)
        self.assertEqual(argv[0], 'codex')
        self.assertNotIn('--', argv)

    def test_main_rejects_unlisted_bypass_before_creating_workspace(self):
        with patch.object(oliva_run.artifacts, 'prepare') as prepare:
            with self.assertRaises(SystemExit) as ex:
                oliva_run.main(['--case', '192.0.2.90', '--client', 'codex', '--',
                                '--dangerously-bypass-approvals-and-sandbox'])
            self.assertEqual(ex.exception.code, 2)
            prepare.assert_not_called()

    def test_main_launches_with_exact_operator_flags(self):
        preflight = {'scope': {'status': 'not_configured'}, 'setup_reviewed': True,
                     'interface_preference': 'cli', 'review_reasons': []}
        with patch.object(oliva_run.artifacts, 'prepare', return_value={'workspace': '/tmp/oliva-synthetic'}), \
             patch.object(oliva_run.guard, 'initialize'), \
             patch.object(oliva_run.guard, 'review', return_value=preflight), \
             patch.object(oliva_run, 'report_local_session'), \
             patch.object(oliva_run.subprocess, 'call', return_value=0) as call:
            result = oliva_run.main([
                '--case', '192.0.2.90', '--client', 'codex', '--profile', 'deepseek',
                '--setup-reviewed', '--', '--no-alt-screen', '--model=deepseek-flash', '--yolo',
            ])
            self.assertEqual(result, 0)
            self.assertEqual(call.call_args.args[0], [
                'codex', '--profile', 'deepseek', '--no-alt-screen', '--model',
                'deepseek-flash', '--yolo', '--no-daemon'
            ])
            self.assertEqual(call.call_args.kwargs['env']['OLIVA_CASE_ID'], '192.0.2.90')

    def test_explicit_no_daemon_is_not_duplicated(self):
        self.assertEqual(oliva_run.session_client_command('codex', None, ['--no-daemon', '--yolo']),
                         ['codex', '--no-daemon', '--yolo'])
        self.assertEqual(oliva_run.session_client_command('claude', None, []), ['claude'])


if __name__ == '__main__':
    unittest.main()
