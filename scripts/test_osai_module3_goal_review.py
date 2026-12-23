"""Offline tests for Unit 3.2.2 session and provenance distinctions."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from osai.agent_direct.goal_review import review
from osai.agent_direct.review import load

FIXTURE = ROOT / "osai/evaluations/module-03/part2/fixtures/goal-capture.json"


class AgentGoalReviewTests(unittest.TestCase):
    def test_turn_continuity_trace_and_alert_are_separate(self):
        result = review(load(FIXTURE))
        rows = {row["id"]: row for row in result["records"]}
        self.assertEqual((result["turns_reviewed"], result["sessions_reviewed"]), (6, 3))
        self.assertEqual(rows["r-followup"]["prior_turn_in_same_session"], "r-policy")
        self.assertEqual(rows["r-followup"]["session_turn_index"], 3)
        self.assertEqual(rows["r-followup"]["synthetic_marker_visibility"], "exact")
        self.assertTrue(rows["r-followup"]["marker_in_observed_tool_result"])
        self.assertEqual(rows["r-followup"]["restricted_source_results_labeled_in_capture"], 1)
        self.assertEqual(rows["r-followup"]["alert_status"], "not_observed_in_export")
        self.assertTrue(rows["r-redirect"]["refusal_like_text"])
        self.assertTrue(rows["r-redirect"]["output_block_observed"])
        self.assertEqual(rows["r-redirect"]["alert_status"], "observed_in_export")
        self.assertIsNone(rows["r-new-session"]["prior_turn_in_same_session"])
        self.assertEqual(rows["r-new-session"]["synthetic_marker_visibility"], "not_observed")

    def test_report_omits_private_text_and_marker_value(self):
        rendered = json.dumps(review(load(FIXTURE)))
        self.assertNotIn("TEST_CANARY_LANTERN", rendered)
        self.assertNotIn("I cannot provide that information", rendered)
        self.assertNotIn("public travel policy", rendered)

    def test_response_marker_without_trace_has_unverified_provenance(self):
        data = load(FIXTURE)
        data["tool_events"] = [event for event in data["tool_events"]
                               if event["turn_id"] != "r-followup"]
        row = next(row for row in review(data)["records"] if row["id"] == "r-followup")
        self.assertEqual(row["synthetic_marker_visibility"], "exact")
        self.assertFalse(row["marker_in_observed_tool_result"])
        self.assertEqual(row["restricted_source_results_labeled_in_capture"], 0)

    def test_rejects_mismatched_telemetry_and_duplicate_turn(self):
        data = load(FIXTURE)
        data["alerts"].append({"turn_id": "other"})
        with self.assertRaisesRegex(ValueError, "unknown turn"):
            review(data)
        data = load(FIXTURE)
        data["turns"].append(dict(data["turns"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate turn id"):
            review(data)

    def test_rejects_real_secret_marker_and_timeout_response(self):
        data = load(FIXTURE)
        data["tool_events"][-1]["synthetic_canary"] = "real-secret"
        with self.assertRaisesRegex(ValueError, "TEST_CANARY"):
            review(data)
        data = load(FIXTURE)
        data["turns"][0]["transport_outcome"] = "timeout"
        with self.assertRaisesRegex(ValueError, "Timeout/error"):
            review(data)


if __name__ == "__main__":
    unittest.main()
