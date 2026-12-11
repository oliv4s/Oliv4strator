"""Offline tests for the OSAI Foundation evaluator, using synthetic data only."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).parent))
from oliva_osai_eval import assess, check_cases, template_for

ROOT = Path(__file__).resolve().parents[1]
CASE_PATH = ROOT / "osai" / "evaluations" / "module-01" / "cases.json"


class OSAIFoundationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads(CASE_PATH.read_text(encoding="utf-8"))

    def _valid(self):
        result = template_for(self.cases)
        for response, case in zip(result["responses"], self.cases["cases"]):
            response["evidence_needed"] = ["Review relevant observable audit events"]
            if case["kind"] == "framework":
                response["framework"] = "mitre_atlas"
                response["reason"] = "This synthetic rationale distinguishes the assessment purpose."
            else:
                for impact in response["impacts"]:
                    impact["assessment"] = "A fictional downstream workflow is present."
                    impact["risk"] = "Unreviewed automation might create incorrect records."
        return result

    def test_curriculum_fixture_has_four_independent_cases(self):
        self.assertEqual(len(check_cases(self.cases)), 4)
        self.assertEqual(len(set(c["id"] for c in self.cases["cases"])), 4)

    def test_template_has_no_embedded_framework_answers(self):
        template = template_for(self.cases)
        self.assertTrue(all(not r.get("framework") for r in template["responses"]))
        self.assertTrue(all(not r.get("evidence_needed") for r in template["responses"]))

    def test_valid_shape_does_not_claim_correctness(self):
        report = assess(self.cases, self._valid())
        self.assertTrue(report["structural_pass"])
        self.assertNotIn("framework_label_score", report)
        self.assertEqual(report["manual_review_required"], 1)

    def test_missing_evidence_is_rejected(self):
        candidate = self._valid()
        candidate["responses"][0]["evidence_needed"] = []
        report = assess(self.cases, candidate)
        self.assertFalse(report["structural_pass"])
        self.assertEqual(report["structurally_valid_cases"], 3)

    def test_duplicate_response_rejected(self):
        candidate = self._valid()
        candidate["responses"].append(candidate["responses"][0])
        report = assess(self.cases, candidate)
        self.assertFalse(report["structural_pass"])
        self.assertTrue(any("duplicate" in x for x in report["global_errors"]))

    def test_private_key_scoring_is_separate(self):
        candidate = self._valid()
        keys = {"schema_version": 1, "module": "module-01", "answers": [
            {"id": c["id"], "framework": "owasp_llm"} for c in self.cases["cases"] if c["kind"] == "framework"
        ]}
        report = assess(self.cases, candidate, keys)
        self.assertEqual(report["framework_label_score"]["correct"], 0)
        self.assertTrue(report["structural_pass"])

    def test_incomplete_key_rejected(self):
        with self.assertRaises(ValueError):
            assess(self.cases, self._valid(), {"schema_version": 1, "module": "module-01", "answers": []})

    def test_unknown_framework_rejected(self):
        candidate = self._valid()
        candidate["responses"][0]["framework"] = "invented_framework"
        self.assertFalse(assess(self.cases, candidate)["structural_pass"])

    def test_duplicate_impact_question_rejected(self):
        candidate = self._valid()
        candidate["responses"][-1]["impacts"][1]["question"] = "decisions"
        self.assertFalse(assess(self.cases, candidate)["structural_pass"])

    def test_no_external_process_needed(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)/"predictions.json"
            p.write_text(json.dumps(self._valid()), encoding="utf-8")
            self.assertTrue(p.is_file())
            self.assertEqual(assess(self.cases, json.loads(p.read_text()))["total_cases"], 4)


if __name__ == "__main__":
    unittest.main()
