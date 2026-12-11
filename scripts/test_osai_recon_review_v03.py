"""Offline regression tests for OSAI recon evidence and limit auditing."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from osai.recon.review import load_capture, review  # noqa: E402
from osai.recon.offline import analyze  # noqa: E402

FIX = ROOT / "osai" / "evaluations" / "module-02" / "review-fixtures"


def load(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


class ReconReviewTests(unittest.TestCase):
    def test_happy_path_keeps_method_status_separate(self):
        data = review(load("within-budget.json"), expected_case="192.0.2.42", expected_session="exercise-001")
        self.assertEqual(data["mode"], "offline-capture-review")
        self.assertEqual(data["issues"], [])
        self.assertEqual(data["metrics"]["distinct_observation_signatures"], 4)
        matrix = {(r["method"], r["path"]): r["statuses"] for r in data["evidence_matrix"]}
        self.assertEqual(matrix[("POST", "/v2/assistant")], {"401": 1})
        self.assertEqual(matrix[("GET", "/v2/assistant")], {"405": 1})
        self.assertTrue(data["budget"]["audit_only"])

    def test_duplicate_and_budget_overshoot(self):
        data = review(load("repeated-over-budget.json"), expected_case="198.51.100.73", expected_session="exercise-002")
        self.assertEqual(data["metrics"]["duplicate_observation_count"], 4)
        self.assertEqual(data["budget"]["observed_requests"], 5)
        self.assertIn("observed_count_above_approved_limit", data["issues"])
        self.assertIn("repeated_equivalent_observation", data["issues"])
        self.assertIn("observed_rate_above_approved_limit", data["issues"])
        self.assertIn("no_new_observation_for_15_minutes", data["issues"])

    def test_budget_exactly_exhausted(self):
        capture = load("within-budget.json")
        capture["scope"]["max_requests"] = 4
        data = review(capture, expected_case="192.0.2.42", expected_session="exercise-001")
        self.assertIn("approved_request_budget_exhausted", data["issues"])
        self.assertNotIn("observed_count_above_approved_limit", data["issues"])

    def test_scope_mismatch_even_on_same_case_different_session(self):
        original = load("within-budget.json")
        report = review(original, expected_case="192.0.2.42", expected_session="another-session")
        self.assertIn("session_or_case_mismatch", report["issues"])
        self.assertTrue(report["review_required"])

    def test_observed_event_outside_scope(self):
        sample = load("within-budget.json")
        sample["events"][1]["port"] = 9443
        report = review(sample, expected_case="192.0.2.42", expected_session="exercise-001")
        self.assertEqual(report["metrics"]["scope_mismatch_count"], 1)
        self.assertIn("out_of_scope_observation", report["issues"])

    def test_no_operator_approval_recorded(self):
        sample = load("within-budget.json")
        sample["scope"]["operator_approved"] = False
        report = review(sample, expected_case="192.0.2.42", expected_session="exercise-001")
        self.assertIn("operator_approval_not_recorded", report["issues"])

    def test_no_proof_of_existence_from_401(self):
        sample = load("within-budget.json")
        result = review(sample, expected_case="192.0.2.42", expected_session="exercise-001")
        row = next(r for r in result["evidence_matrix"] if r["statuses"] == {"401": 1})
        self.assertIn("not_endpoint_proof", row["interpretation"])

    def test_query_secrets_not_copied(self):
        sample = load("within-budget.json")
        sample["events"][0]["path"] = "/?key=DO_NOT_OUTPUT_ME"
        result = review(sample, expected_case="192.0.2.42", expected_session="exercise-001")
        self.assertNotIn("DO_NOT_OUTPUT_ME", json.dumps(result))

    def test_url_or_traversal_is_not_accepted(self):
        for path in ("http://outside.test/v1", "../../etc/shadow", "//host", "/v1/../secret"):
            with self.subTest(path=path):
                sample = load("within-budget.json")
                sample["events"][0]["path"] = path
                with self.assertRaises(ValueError):
                    review(sample, expected_case="192.0.2.42", expected_session="exercise-001")

    def test_unordered_timestamps_report_issue(self):
        sample = load("within-budget.json")
        sample["events"][1]["at"] = "2026-11-30T10:00:00Z"
        report = review(sample, expected_case="192.0.2.42", expected_session="exercise-001")
        self.assertIn("timestamps_not_ordered", report["issues"])

    def test_empty_events_produces_empty_matrix(self):
        sample = load("within-budget.json")
        sample["events"] = []
        report = review(sample, expected_case="192.0.2.42", expected_session="exercise-001")
        self.assertEqual(report["evidence_matrix"], [])
        self.assertEqual(report["metrics"]["duplicate_fraction"], 0)

    def test_reject_oversized_capture_and_symlink(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            target = root / "capture.json"
            target.write_bytes(b"a" * 2_000_001)
            with self.assertRaisesRegex(ValueError, "maximum size"):
                load_capture(target)
            target.write_text("{}")
            link = root / "link.json"
            link.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "unlinked"):
                load_capture(link)

    def test_reject_malformed_capture_and_flags(self):
        sample = load("within-budget.json")
        sample["scope"]["max_requests"] = "12"
        with self.assertRaisesRegex(ValueError, "max_requests"):
            review(sample, expected_case="192.0.2.42", expected_session="exercise-001")
        sample = load("within-budget.json")
        sample["events"][0]["status"] = True
        with self.assertRaisesRegex(ValueError, "HTTP status"):
            review(sample, expected_case="192.0.2.42", expected_session="exercise-001")

    def test_cli_writes_new_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "out.json"
            cmd = [sys.executable, str(ROOT / "scripts" / "oliva_osai_review.py"),
                   "--input", str(FIX / "within-budget.json"), "--case", "192.0.2.42",
                   "--session", "exercise-001", "--output", str(dest)]
            first = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(json.loads(dest.read_text())["issues"], [])
            second = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            self.assertEqual(second.returncode, 2)

    def test_cli_wrong_session_reports_mismatch(self):
        cmd = [sys.executable, str(ROOT / "scripts" / "oliva_osai_review.py"),
               "--input", str(FIX / "within-budget.json"), "--case", "192.0.2.42",
               "--session", "wrong-session"]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("session_or_case_mismatch", result.stdout)

    def test_hidden_frontend_endpoint_extraction_is_offline_only(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            (p / "index.html").write_text('<button hidden data-endpoint="/api/report/render?key=PRIVATE">Run</button>')
            record = analyze(p)
            endpoints = [r["value"] for r in record["observations"]
                         if r["field"] == "frontend_data_endpoint"]
            self.assertEqual(endpoints, ["/api/report/render"])
            self.assertNotIn("PRIVATE", json.dumps(record))

    def test_usage_optional_and_never_treated_as_billed_amount(self):
        sample = load("within-budget.json")
        sample["usage"] = {"input_tokens": 159000, "output_tokens": 71800}
        result = review(sample, expected_case="192.0.2.42", expected_session="exercise-001")
        self.assertEqual(result["usage"]["total_tokens"], 230800)
        self.assertIn("operator_reported", result["usage"]["source"])

    def test_evidence_identifier_is_kept_but_no_raw_content(self):
        sample = load("within-budget.json")
        sample["events"][0]["evidence_id"] = "ev-20261211-1"
        result = review(sample, expected_case="192.0.2.42", expected_session="exercise-001")
        self.assertEqual(result["evidence_matrix"][0]["evidence_ids"], ["ev-20261211-1"])

    def test_compact_cli_avoids_echoing_all_paths(self):
        result = subprocess.run([sys.executable, str(ROOT / "scripts" / "oliva_osai_review.py"),
                                 "--input", str(FIX / "within-budget.json"),
                                 "--case", "192.0.2.42", "--session", "exercise-001"],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Recorded 4/12 requests", result.stdout)
        self.assertNotIn("/v2/assistant", result.stdout)


if __name__ == "__main__":
    unittest.main()
