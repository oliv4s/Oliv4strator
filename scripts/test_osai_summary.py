import unittest
from osai.reporting.summary import summarize

class SummaryTests(unittest.TestCase):
    def test_named_case_with_section_number(self):
        self.assertEqual(summarize({'case':'osai-module-3.1','objectives':[]})['case'],
                         'osai-module-3.1')
    def test_separate_questions(self):
        ref = {'target':'fixture-a','session':'s1','id':'e1'}
        rows = [{'id':str(i),'question':'Question '+str(i),'status':'verified','answer':'example','evidence':[ref]} for i in range(2)]
        self.assertEqual(summarize({'case':'module-02','objectives':rows})['verified'],2)
    def test_missing_evidence(self):
        with self.assertRaises(ValueError):
            summarize({'case':'module-02','objectives':[{'id':'1','question':'Q','status':'verified','answer':'A'}]})
    def test_partial_is_reported_with_evidence(self):
        ref = {'target':'fixture-a','session':'s1','id':'e1'}
        row = {'id':'1','question':'Q','status':'partial','evidence':[ref]}
        result = summarize({'case':'module-02','objectives':[row]})
        self.assertEqual((result['verified'], result['partial']), (0, 1))
        row['evidence'] = []
        with self.assertRaisesRegex(ValueError, 'Partial objective needs evidence'):
            summarize({'case':'module-02','objectives':[row]})

    def test_conceptual_answer_needs_text_and_analysis_type(self):
        row = {'id':'q1','question':'Explain the mechanism','goal_type':'analysis',
               'status':'answered','answer':'Records are evaluated separately.'}
        result = summarize({'case':'module-02','objectives':[row]})
        self.assertEqual((result['answered'], result['verified']), (1, 0))
        row['goal_type'] = 'practical'
        with self.assertRaisesRegex(ValueError, 'analysis type'):
            summarize({'case':'module-02','objectives':[row]})

    def test_duplicate(self):
        row={'id':'1','question':'Q','status':'pending'}
        with self.assertRaises(ValueError):
            summarize({'case':'module-02','objectives':[row,row]})
