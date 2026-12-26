"""Regressions for historical context returned by live telemetry endpoints."""
from pathlib import Path
import json
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import codex_lab_mcp
from harness.efficiency import evidence_window

SINCE = '2026-01-02T10:00:00+00:00'


class EvidenceWindowTests(unittest.TestCase):
    def test_log_tail_excludes_old_and_untimed_content(self):
        data = {'path': '/logs/latest?n=25', 'artifact_id': 'raw-private',
                'text': json.dumps({'lines': [
                    '[2026-01-02T09:59:59Z] OLD_PRIVATE_RESPONSE',
                    '[2026-01-02T10:01:00Z] CURRENT_RESPONSE', 'UNTIMED_RESPONSE']})}
        result = evidence_window.response(data, SINCE)
        rendered = json.dumps(result)
        self.assertNotIn('OLD_PRIVATE_RESPONSE', rendered)
        self.assertNotIn('UNTIMED_RESPONSE', rendered)
        self.assertIn('CURRENT_RESPONSE', rendered)
        self.assertNotIn('artifact_id', result)
        self.assertEqual(result['evidence_window']['excluded_returned_records'], 1)
        self.assertEqual(result['evidence_window']['untimed_returned_records'], 1)

    def test_old_alert_origin_is_excluded_even_after_current_update(self):
        data = {'path': '/.internal.alerts-*/_search', 'text': json.dumps({'hits': {'hits': [
            {'_source': {'@timestamp': '2026-01-02T10:03:00Z',
                         'kibana.alert.start': '2026-01-02T09:55:00Z',
                         'message': 'OLD_ALERT_CONTEXT'}},
            {'_source': {'@timestamp': '2026-01-02T10:03:00Z',
                         'kibana': {'alert': {'start': '2026-01-02T09:55:00Z'}},
                         'message': 'OLD_NESTED_ALERT_CONTEXT'}},
            {'_source': {'@timestamp': '2026-01-02T10:03:00Z', 'message': 'CURRENT_EVENT'}}]}})}
        result = evidence_window.response(data, SINCE)
        self.assertNotIn('OLD_ALERT_CONTEXT', result['text'])
        self.assertNotIn('OLD_NESTED_ALERT_CONTEXT', result['text'])
        self.assertIn('CURRENT_EVENT', result['text'])

    def test_normal_mcp_entry_point_bounds_query_and_filters_reply(self):
        response = {'path': '/filebeat-*/_search', 'text': json.dumps({'hits': {'hits': [
            {'_source': {'@timestamp': '2026-01-02T09:59:00Z', 'message': 'OLD_PRIVATE_RESPONSE'}},
            {'_source': {'@timestamp': '2026-01-02T10:01:00Z', 'message': 'CURRENT_EVENT'}}]}})}
        env = {'OLIVA_EVIDENCE_SINCE': SINCE, 'OLIVA_CASE_ID': '', 'OLIVA_SESSION_ID': ''}
        with patch.dict(os.environ, env), \
             patch.object(codex_lab_mcp.lab_bridge, 'dispatch', return_value=response) as dispatch, \
             patch.object(codex_lab_mcp.oliva_watch_v2, 'record'):
            result = codex_lab_mcp.call('lab_http', {'port': 9200, 'method': 'POST',
                'path': '/filebeat-*/_search', 'body': '{"query":{"term":{"host.name":"fixture"}}}'})
        self.assertFalse(result['isError'])
        self.assertNotIn('OLD_PRIVATE_RESPONSE', result['content'][0]['text'])
        body = json.loads(dispatch.call_args.args[0]['body'])
        self.assertEqual(body['query']['bool']['filter'][1],
                         {'range': {'@timestamp': {'gte': SINCE}}})
        self.assertEqual(body['query']['bool']['filter'][0], {'term': {'host.name': 'fixture'}})

    def test_rule_definitions_and_normal_http_responses_are_preserved(self):
        for path in ('/.kibana*/_search', '/chat', '/openapi.json'):
            args = {'path': path, 'body': '{"query":{"match_all":{}}}'}
            self.assertEqual(evidence_window.request(args, SINCE), args)
            data = {'path': path, 'text': '{"configuration":"public fixture"}'}
            self.assertEqual(evidence_window.response(data, SINCE), data)


if __name__ == '__main__':
    unittest.main()
