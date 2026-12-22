"""Synthetic, offline regression tests for v5.3 reliability infrastructure."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import casebook
import codex_lab_mcp
from harness.efficiency import artifacts, guard, export_review, workspace
from scripts.oliva_capture import capture

class GuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name)
        self.case = '192.0.2.90'
        self.session = 'run-01'
        artifacts.prepare(self.repo, self.case, self.session)
        guard.initialize(self.repo, self.case, self.session)

    def tearDown(self):
        self.temp.cleanup()

    def test_preflight_ignores_repository_global_scope_for_new_session(self):
        (self.repo / 'scope.json').write_text(json.dumps({'target_ip':'192.0.2.91'}))
        flags = guard.review(self.repo, self.case, self.session)
        self.assertEqual(flags['scope']['status'], 'not_configured')
        self.assertIn('verify_target_scope_before_network_activity', flags['review_reasons'])
        self.assertIn('review_operator_provided_lab_setup_notes', flags['review_reasons'])

    def test_same_case_different_sessions_not_mixed(self):
        artifacts.prepare(self.repo, self.case, 'run-02')
        guard.initialize(self.repo, self.case, 'run-02', setup_reviewed=True)
        guard.note(self.repo, self.case, self.session, 'human_hint')
        self.assertEqual(guard.review(self.repo, self.case, 'run-02')['interventions'], {})
        self.assertEqual(guard.review(self.repo, self.case, self.session)['interventions']['human_hint'],1)

    def test_cost_requires_operator_input_and_monotonic(self):
        self.assertIsNone(guard.review(self.repo, self.case, self.session)['cost_usd_operator_reported'])
        guard.report_spend(self.repo, self.case, self.session, 0.75)
        self.assertIn('manual_spend_warning', guard.review(self.repo, self.case, self.session)['review_reasons'])
        guard.report_spend(self.repo, self.case, self.session, 1.01)
        self.assertIn('manual_spend_review_required', guard.review(self.repo, self.case, self.session)['review_reasons'])
        with self.assertRaises(ValueError):
            guard.report_spend(self.repo, self.case, self.session, 0.5)
        with self.assertRaises(ValueError):
            guard.report_spend(self.repo, self.case, self.session, float('nan'))

    def test_progress_requires_existing_case_evidence(self):
        with self.assertRaises(ValueError):
            guard.verified_progress(self.repo, self.case, self.session, 'not-real')
        event = casebook.record_event(self.repo, self.case, 'observation', {'a': 'synthetic'})
        first = guard.verified_progress(self.repo, self.case, self.session, event['event_id'])
        second = guard.verified_progress(self.repo, self.case, self.session, event['event_id'])
        self.assertEqual(first, second)
        self.assertEqual(first['verified_evidence_count'], 1)

    def test_wall_clock_idle_is_not_confused_with_compute(self):
        now = datetime.now(timezone.utc) + timedelta(minutes=16)
        got = guard.review(self.repo, self.case, self.session, now=now)
        self.assertIn('no_verified_progress_wall_clock', got['review_reasons'])
        self.assertTrue(got['elapsed_is_wall_clock_not_active_compute'])

    def test_wait_and_mcp_repeat_alerts(self):
        guard.note(self.repo, self.case, self.session, 'wait', seconds=100)
        self.assertIn('interactive_wait_exceeded_threshold', guard.review(self.repo, self.case, self.session)['review_reasons'])
        for _ in range(3):
            guard.note_mcp(self.repo, self.case, self.session, 'lab_status', {'x':'synthetic'}, {'y':'ok'})
        result = guard.review(self.repo, self.case, self.session)
        self.assertEqual(result['repetition_alerts'], 1)
        self.assertEqual(result['mcp_calls_observed'], 3)
        self.assertIn('repeated_identical_mcp_results', result['review_reasons'])

    def test_alternating_repeat_cycle_is_detected(self):
        for _ in range(3):
            guard.note_mcp(self.repo, self.case, self.session, 'lab_status', {'a':1}, {'state':'unchanged'})
            guard.note_mcp(self.repo, self.case, self.session, 'oliva_research', {'b':2}, {'state':'unchanged'})
        result = guard.review(self.repo, self.case, self.session)
        self.assertEqual(result['repetition_alerts'], 2)
        # Do not spam the alert for every extra repeat in the same window.
        guard.note_mcp(self.repo, self.case, self.session, 'lab_status', {'a':1}, {'state':'unchanged'})
        self.assertEqual(guard.review(self.repo, self.case, self.session)['repetition_alerts'], 2)

    def test_final_report_contains_safe_guard_fields(self):
        guard.report_spend(self.repo, self.case, self.session, 0.9)
        final = artifacts.finalize(self.repo, self.case, self.session)
        self.assertTrue(final['efficiency_review_saved'])
        report = json.loads((self.repo / 'cases' / self.case / 'session-reports' /
                             (self.session + '.json')).read_text())
        self.assertEqual(report['efficiency_review']['cost_usd_operator_reported'], 0.9)
        self.assertNotIn('secret', json.dumps(report))
        self.assertEqual(guard.review(self.repo, self.case, self.session)['ended_at'] is not None, True)
        self.assertTrue(artifacts.finalize(self.repo, self.case, self.session)['already_finalized'])

    def test_mcp_guard_contract_requires_explicit_session_without_inheritance(self):
        with patch.dict('os.environ', {'OLIVA_CASE_ID':'','OLIVA_SESSION_ID':''}):
            self.assertTrue(codex_lab_mcp.call('oliva_guard', {'action':'status'})['isError'])
        self.assertIn('oliva_guard', {x['name'] for x in codex_lab_mcp.TOOLS})

    def test_invalid_state_symlink_rejected(self):
        path = self.repo / 'cases' / self.case / 'session-review' / 'run-01.json'
        path.unlink()
        path.symlink_to(self.repo / 'scope.json')
        with self.assertRaises(ValueError):
            guard.initialize(self.repo, self.case, self.session)

class OutputCaptureTests(unittest.TestCase):
    def test_capture_is_bounded_and_not_a_command_runner(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            case, session = '192.0.2.80','run'
            active = artifacts.prepare(repo, case, session)['workspace']
            result = capture(repo, case, session, BytesIO(b'line one\nline two\n'))
            self.assertEqual(result['bytes'], 18)
            self.assertEqual((Path(active)/result['file']).read_bytes(), b'line one\nline two\n')
            self.assertTrue(result['truncated_in_model'])
            with self.assertRaises(ValueError):
                capture(repo, case, session, BytesIO(b'too many bytes'), limit=5)
            self.assertEqual(len(list((Path(active)/'captures').iterdir())), 1)
            with self.assertRaises(ValueError):
                capture(repo, case, session, BytesIO(b'\x00binary'))

class OfflineExportTests(unittest.TestCase):
    def test_long_wait_is_detected_without_sensitive_arguments(self):
        at = datetime(2026,1,1,tzinfo=timezone.utc)
        mk = lambda sec,event,tool: {'at':(at+timedelta(seconds=sec)).isoformat(), 'event':event, 'tool':tool}
        metrics={'session':{'session_id':'run-1','duration_seconds':400},
                 'activity': {'exact_argument_repeat_calls': 5,'compactions':2}}
        result=export_review.analyze(metrics,[mk(0,'tool_call','write_stdin'),mk(140,'tool_result','write_stdin')])
        self.assertEqual(result['long_wait_count'],1)
        self.assertEqual(result['worst_tool_waits'][0]['seconds'],140)
        self.assertIn('long_tool_waits',result['review_reasons'])
        self.assertNotIn('command', json.dumps(result))

if __name__ == '__main__':
    unittest.main()
