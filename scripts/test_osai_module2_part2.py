from __future__ import annotations
import json
from pathlib import Path
import tempfile
import unittest

from osai.rag.review import review as rag_review, load as rag_load
from osai.detection.review import review as siem_review, load as siem_load

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / 'osai/evaluations/module-02/part2/fixtures'

class RagReviewTests(unittest.TestCase):
    def test_distinguishes_empty_populated_and_missing_sources(self):
        data = rag_review(rag_load(FIX / 'rag-responses.json'))
        self.assertEqual(data['records_reviewed'], 3)
        self.assertEqual(data['retrieval_evidence_records'], 1)
        self.assertEqual(data['empty_source_records'], 1)
        self.assertEqual(data['records'][2]['interpretation'], 'insufficient_metadata_to_assess_retrieval')

    def test_redacts_answer_and_snippet_values(self):
        data = rag_review(rag_load(FIX / 'rag-responses.json'))
        serialized = json.dumps(data)
        self.assertNotIn('synthetic answer', serialized)
        self.assertNotIn('synthetic snippet', serialized)
        self.assertTrue(data['records'][1]['source_metadata'][0]['snippet_omitted'])

    def test_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / 'src.json'; src.write_text('{"responses":[]}')
            link = Path(td) / 'link.json'; link.symlink_to(src)
            with self.assertRaises(ValueError): rag_load(link)

class SiemReviewTests(unittest.TestCase):
    def test_reports_fields_rules_and_missing_fields(self):
        data = siem_review(siem_load(FIX / 'siem-export.json'))
        self.assertEqual(data['events_reviewed'], 2)
        self.assertEqual(data['alert_rule_counts']['DEMO-RAG-01'], 1)
        self.assertIn('rule.id', data['observed_fields'])
        self.assertIn('destination.ip', data['missing_recommended_fields'])

    def test_rejects_invalid_shape(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'bad.json'; p.write_text('{"items":[]}')
            with self.assertRaises(ValueError): siem_load(p)

if __name__ == '__main__':
    unittest.main()
