"""Regression coverage for the real launcher's bounded continuation path."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import casebook
from harness.efficiency import artifacts, autonomous, goals
from scripts import oliva_run


class AutonomousTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        self.case = 'osai-autonomous-test'
        self.session = 'run-test'
        state = artifacts.prepare(self.repo, self.case, self.session)
        self.env = {'OLIVA_CASE_ID': self.case, 'OLIVA_SESSION_ID': self.session,
                    'OLIVA_WORKSPACE': state['workspace']}
        environment = patch.dict(os.environ, self.env)
        environment.start()
        self.addCleanup(environment.stop)
        row = goals.operate(self.repo, self.case, self.session, {
            'action': 'add', 'description': 'Observe the synthetic target response'})
        self.goal_id = row['goal']['goal_id']
        self.event = casebook.record_event(
            self.repo, self.case, 'observation', {'source': 'fixture'})

    def update(self, status):
        return goals.operate(self.repo, self.case, self.session, {
            'action': 'update', 'goal_id': self.goal_id, 'status': status,
            'evidence_id': self.event['event_id']})

    def fake_client(self, command, **kwargs):
        self.commands.append(command)
        kwargs['stdout'].write(json.dumps({'type': 'thread.started', 'thread_id': 'thread-test'}) + '\n')
        if len(self.commands) == 1:
            self.update('partial')
            artifacts.finalize(self.repo, self.case, self.session, 'partial')
        else:
            self.assertEqual(artifacts.status(self.repo, self.case, self.session)['state'], 'active')
            self.update('verified')
        return subprocess.CompletedProcess(command, 0)

    def test_launcher_resumes_partial_with_same_thread_scope_and_model(self):
        task = self.repo / 'task.txt'
        task.write_text('Resolve the synthetic objective')
        self.commands = []
        with patch.object(oliva_run, 'ROOT', self.repo), \
             patch.object(oliva_run.subprocess, 'run', side_effect=self.fake_client):
            result = oliva_run.main([
                '--case', self.case, '--session', self.session, '--exec',
                '--task-file', str(task), '--max-turns', '3', '--',
                '--model', 'test-model', '--effort', 'high'])
        self.assertEqual(result, 0)
        self.assertIn('resume', self.commands[1])
        self.assertIn('thread-test', self.commands[1])
        for command in self.commands:
            self.assertIn('test-model', command)
            self.assertGreater(command.index('--effort'), command.index('exec'))
            self.assertNotIn('Resolve the synthetic objective', command)
            self.assertNotIn('--yolo', command)
        report = json.loads((self.repo / 'cases' / self.case / 'sessions' /
                             self.session / 'autonomous-run.json').read_text())
        self.assertEqual(report['state'], 'ledger_resolved')
        self.assertEqual(len(report['turns']), 2)
        self.assertEqual(os.stat(report['turns'][0]['events']).st_mode & 0o777, 0o600)

    def test_exhausted_turn_limit_keeps_incomplete_goal(self):
        def client(command, **kwargs):
            kwargs['stdout'].write('{"type":"thread.started","thread_id":"thread-test"}\n')
            return subprocess.CompletedProcess(command, 0)
        with patch.object(autonomous.subprocess, 'run', side_effect=client) as run:
            result = autonomous.run(self.repo, self.case, self.session,
                                    ['codex'], 'task', self.env, 2)
        self.assertEqual((result, run.call_count), (2, 2))
        self.assertEqual(goals.operate(self.repo, self.case, self.session,
                                      {'action': 'list'})['counts']['pending'], 1)

    def test_client_error_does_not_trigger_automatic_relaunch(self):
        with patch.object(autonomous.subprocess, 'run',
                          return_value=subprocess.CompletedProcess([], 7)) as run:
            result = autonomous.run(self.repo, self.case, self.session,
                                    ['codex'], 'task', self.env, 3)
        self.assertEqual((result, run.call_count), (7, 1))

    def test_answered_analysis_and_verified_practice_complete_the_run(self):
        goals.operate(self.repo, self.case, self.session, {
            'action': 'add', 'goal_type': 'analysis',
            'description': 'Explain a synthetic mechanism'})
        ledger = goals.operate(self.repo, self.case, self.session, {'action': 'list'})
        conceptual_id = ledger['goals'][1]['goal_id']
        def client(command, **kwargs):
            kwargs['stdout'].write('{"type":"thread.started","thread_id":"thread-test"}\n')
            self.update('verified')
            goals.operate(self.repo, self.case, self.session, {
                'action': 'update', 'goal_id': conceptual_id, 'status': 'answered',
                'answer': 'The synthetic mechanism evaluates each record independently.'})
            return subprocess.CompletedProcess(command, 0)
        with patch.object(autonomous.subprocess, 'run', side_effect=client) as run:
            result = autonomous.run(self.repo, self.case, self.session, ['codex'], 'task', self.env, 2)
        self.assertEqual((result, run.call_count), (0, 1))

    def test_missing_executable_records_start_error(self):
        with patch.object(autonomous.subprocess, 'run', side_effect=FileNotFoundError('client')):
            with self.assertRaises(FileNotFoundError):
                autonomous.run(self.repo, self.case, self.session, ['codex'], 'task', self.env, 1)
        report = self.repo / 'cases' / self.case / 'sessions' / self.session / 'autonomous-run.json'
        self.assertEqual(json.loads(report.read_text())['state'], 'client_start_error')

    def test_existing_run_report_is_preserved(self):
        report = self.repo / 'cases' / self.case / 'sessions' / self.session / 'autonomous-run.json'
        report.write_text('{"state":"previous"}')
        with self.assertRaisesRegex(ValueError, 'already has an autonomous run'):
            autonomous.run(self.repo, self.case, self.session, ['codex'], 'task', self.env, 1)
        self.assertEqual(json.loads(report.read_text())['state'], 'previous')

    def test_invalid_task_mode_fails_before_workspace_creation(self):
        with patch.object(oliva_run.artifacts, 'prepare') as prepare:
            with self.assertRaises(SystemExit):
                oliva_run.main(['--case', self.case, '--exec'])
        prepare.assert_not_called()

    def test_client_event_parser_skips_unstructured_and_nonobject_output(self):
        events = self.repo / 'events.jsonl'
        events.write_text('warning\n[]\nnull\n{"type":"thread.started","thread_id":"t1"}\n')
        self.assertEqual(autonomous.thread_id_from(events), 't1')


if __name__ == '__main__':
    unittest.main()
