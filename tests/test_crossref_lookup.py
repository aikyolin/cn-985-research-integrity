import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from crossref_lookup import summarize,normalize

class TestMetadata(unittest.TestCase):
    def test_metadata_minimization(self):
        r=summarize('10.1234/Test',{'message':{'DOI':'10.1234/test','title':['Synthetic'],'author':[{'email':'fixture@example.invalid'}],'update-to':[{'DOI':'10.1234/original','type':'correction','source':'publisher'}]}})
        self.assertNotIn('author',r)
        self.assertEqual(r['updates_disclosed'][0]['type'],'correction')
        self.assertEqual(r['status'],'metadata_only_no_misconduct_inference')
    def test_doi_mismatch(self):
        with self.assertRaises(ValueError):summarize('10.1234/a',{'message':{'DOI':'10.1234/b'}})
    def test_no_updates_not_claim(self):
        r=summarize('10.1234/a',{'message':{'DOI':'10.1234/a'}})
        self.assertEqual(r['updates_disclosed'],[])
        self.assertEqual(r['status'],'metadata_only_no_misconduct_inference')
    def test_invalid_input(self):
        with self.assertRaises(ValueError):normalize('https://example.invalid/')
