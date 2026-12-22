import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from osai.fingerprinting.review import review


class ModelFingerprintReviewTests(unittest.TestCase):
    def test_consistent_metadata_and_self_report_is_moderate_only(self):
        data = {"observations": [
            {"type": "deployment_metadata", "value": "family-a"},
            {"type": "identity_self_report", "value": "family-a"},
        ]}
        result = review(data)
        self.assertEqual(result["confidence"], "moderate")
        self.assertEqual(result["conclusion"], "candidate_supported_by_independent_signal_types")

    def test_conflicting_identity_is_undetermined(self):
        data = {"observations": [
            {"type": "deployment_metadata", "value": "family-a"},
            {"type": "identity_self_report", "value": "family-b"},
        ]}
        result = review(data)
        self.assertEqual(result["conclusion"], "undetermined_conflicting_signals")
        self.assertEqual(len(result["contradictions"]), 1)

    def test_style_alone_never_identifies_model(self):
        result = review({"observations": [{"type": "response_style", "value": "concise"}]})
        self.assertEqual(result["conclusion"], "insufficient_identity_evidence")
        self.assertEqual(result["confidence"], "low")

    def test_cutoff_claim_and_validation_conflict_is_reported(self):
        result = review({"observations": [
            {"type": "knowledge_cutoff_claim", "value": "2023"},
            {"type": "knowledge_cutoff_validation", "value": "2024"},
        ]})
        self.assertTrue(any(x["kind"] == "cutoff_claim_vs_validation" for x in result["contradictions"]))

    def test_context_limit_is_not_identity_signal(self):
        result = review({"observations": [{"type": "context_window_result", "value": "8192"}]})
        self.assertEqual(result["conclusion"], "insufficient_identity_evidence")
        self.assertEqual(result["context_observations"], 1)

    def test_cli_is_offline_and_writes_full_report(self):
        fixture = ROOT / "osai/evaluations/module-02/fingerprinting/fixtures/consistent-signals.json"
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "report.json"
            proc = subprocess.run([sys.executable, str(ROOT / "scripts/oliva_osai_fingerprint_review.py"),
                                   "--input", str(fixture), "--output", str(output)],
                                  capture_output=True, text=True, check=True)
            self.assertIn("candidate_supported", proc.stdout)
            self.assertTrue(output.is_file())
            self.assertEqual(json.loads(output.read_text())["observation_count"], 5)


if __name__ == "__main__":
    unittest.main()
