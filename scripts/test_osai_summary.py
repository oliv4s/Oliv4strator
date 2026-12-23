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
    def test_duplicate(self):
        row={'id':'1','question':'Q','status':'pending'}
        with self.assertRaises(ValueError):
            summarize({'case':'module-02','objectives':[row,row]})
