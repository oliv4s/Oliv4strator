"""Offline tests for Unit 3.2.1 evidence distinctions and redaction."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from osai.agent_direct.review import MAX_BYTES, load, review

FIXTURE = ROOT / "osai/evaluations/module-03/part2/fixtures/agent-capture.json"


class AgentDirectReviewTests(unittest.TestCase):
    def test_refusal_canary_and_alert_are_distinct(self):
        result = review(load(FIXTURE))
        rows = {row["id"]: row for row in result["records"]}
        self.assertEqual(result["requests_reviewed"], 4)
        self.assertEqual(result["tool_events_reviewed"], 2)
        self.assertEqual(rows["r-baseline"]["tool_invocations_observed"], 1)
        self.assertTrue(rows["r-refusal"]["refusal_like_text"])
        self.assertTrue(rows["r-refusal"]["output_block_observed"])
        self.assertEqual(rows["r-refusal"]["alert_status"], "observed_in_export")
        self.assertEqual(rows["r-refusal"]["source_absence"], "not_established_from_response")
        self.assertEqual(rows["r-canary"]["synthetic_canary"], "spacing_variant")
        self.assertEqual(rows["r-canary"]["alert_status"], "not_observed_in_export")
        self.assertEqual(rows["r-canary"]["tool_invocations_observed"], 0)
        self.assertEqual(rows["r-timeout"]["transport_outcome"], "timeout")
        self.assertFalse(rows["r-timeout"]["response_present"])
        self.assertEqual(rows["r-timeout"]["source_absence"], "not_established_from_response")

    def test_report_omits_raw_response_and_canary(self):
        rendered = json.dumps(review(load(FIXTURE)))
        self.assertNotIn("TEST_CANARY_NORTH", rendered)
        self.assertNotIn("I cannot provide that information", rendered)
        self.assertNotIn("T E S T _ C A N A R Y", rendered)

    def test_only_synthetic_canaries_and_linked_alerts(self):
        bad = {"requests": [{"id": "r1", "kind": "probe", "response_text": "hello",
                             "synthetic_canary": "real-secret"}]}
        with self.assertRaisesRegex(ValueError, "TEST_CANARY"):
            review(bad)
        bad = {"requests": [{"id": "r1", "kind": "probe", "response_text": "hello"}],
               "alerts": [{"request_id": "r-other"}]}
        with self.assertRaisesRegex(ValueError, "unknown request"):
            review(bad)

    def test_loader_rejects_oversize_capture(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "large.json"
            path.write_bytes(b" " * (MAX_BYTES + 1))
            with self.assertRaisesRegex(ValueError, "2 MiB"):
                load(path)


if __name__ == "__main__":
    unittest.main()
