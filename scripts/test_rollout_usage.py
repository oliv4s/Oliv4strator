"""Offline counter attribution and privacy checks using fictional JSONL only."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import oliva_rollout_usage


class RolloutUsageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'synthetic.jsonl'
        self.meta = {'type': 'session_meta', 'payload': {'id': 'fictional-thread'}}

    def record(self, input_tokens=100, cached=80, output=20, thread='fictional-thread'):
        return {'type': 'token_usage_record', 'timestamp': '2025-01-01T00:01:00Z',
                'payload': {'thread_id': thread,
                            'turn_token_usage': {'input_tokens': 2, 'output_tokens': 1, 'total_tokens': 3},
                            'thread_token_usage': {'input_tokens': input_tokens, 'cached_input_tokens': cached,
                                'output_tokens': output, 'total_tokens': input_tokens + output,
                                'cache_write_input_tokens': 3, 'reasoning_output_tokens': 5}}}

    def read(self, *rows, expected=None):
        self.path.write_text('\n'.join(json.dumps(row) for row in rows), encoding='utf-8')
        return oliva_rollout_usage.summarize(self.path, expected)

    def test_latest_thread_counters_not_sum_or_last_turn(self):
        result = self.read(self.meta, self.record(), self.record(), self.record(160, 120, 40))
        self.assertEqual(result['tokens'], {'input': 160, 'cached_input_subset': 120,
            'uncached_input': 40, 'output': 40, 'reported_total': 200})
        self.assertEqual(result['counter_records'], 3)
        self.assertEqual(result['cache_write_input_tokens'], 3)
        self.assertIsNone(result['cost_usd'])

    def test_legacy_token_count_format(self):
        usage = self.record()['payload']['thread_token_usage']
        event = {'type': 'event_msg', 'payload': {'type': 'token_count',
                 'info': {'total_token_usage': usage, 'last_token_usage': {'total_tokens': 1}}}}
        result = self.read(self.meta, event)
        self.assertEqual(result['tokens']['reported_total'], 120)
        self.assertIn('total_token_usage', result['counter_source'])

    def test_thread_counter_scope_does_not_become_launcher_session_scope(self):
        result = self.read(self.meta, self.record(), expected='fictional-thread')
        self.assertEqual(result['counter_scope'], 'codex_thread')
        self.assertTrue(result['snapshot'])
        self.assertIsNone(result['launcher_session_tokens'])
        self.assertTrue(any('resumed' in note for note in result['limitations']))

    def test_missing_counters_are_unknown_instead_of_zero(self):
        result = self.read(self.meta, {'type': 'event_msg', 'payload': {'type': 'token_count', 'info': None}})
        self.assertFalse(result['available'])
        self.assertIsNone(result['tokens'])

    def test_invalid_counters_cannot_produce_a_plausible_report(self):
        for key, value in (('cached_input_tokens', 101), ('input_tokens', -1),
                           ('output_tokens', True), ('total_tokens', 999),
                           ('cache_write_input_tokens', -1)):
            bad = self.record()
            bad['payload']['thread_token_usage'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.read(self.meta, bad)

    def test_thread_mismatch_is_rejected(self):
        with self.assertRaises(ValueError):
            self.read(self.meta, self.record(thread='other-thread'))
        with self.assertRaises(ValueError):
            self.read(self.meta, self.record(), expected='other-thread')

    def test_messages_reasoning_and_tool_data_are_never_exported(self):
        rows = [{'type': 'response_item', 'payload': {'type': kind, 'text': 'PRIVATE_SENTINEL'}}
                for kind in ('message', 'reasoning', 'function_call', 'function_call_output')]
        result = self.read(self.meta, *rows, self.record())
        self.assertNotIn('PRIVATE_SENTINEL', json.dumps(result))

    def test_counter_reset_is_explicit_and_not_summed(self):
        result = self.read(self.meta, self.record(200, 100, 40), self.record())
        self.assertTrue(result['counter_reset_observed'])
        self.assertEqual(result['counter_scope'], 'latest_counter_after_reset')
        self.assertEqual(result['tokens']['reported_total'], 120)

    def test_invalid_json_error_does_not_echo_private_line(self):
        self.path.write_text('{PRIVATE_SENTINEL', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'line 1') as raised:
            oliva_rollout_usage.summarize(self.path)
        self.assertNotIn('PRIVATE_SENTINEL', str(raised.exception))


if __name__ == '__main__':
    unittest.main()
