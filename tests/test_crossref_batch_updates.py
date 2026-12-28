import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from crossref_batch_updates import extract,lookup
from unittest.mock import patch
from urllib.error import HTTPError
A='10.1234/a'; B='10.1234/b'; C='10.1234/c'; N='10.1234/n'
def payload(rows,total=None):return {'message':{'items':rows,'total-results':len(rows) if total is None else total}}
class BatchTests(unittest.TestCase):
    def test_matching_edges_and_empty(self):
        r=extract([A,B],payload([{'DOI':N,'update-to':[{'DOI':A,'type':'correction'},{'DOI':C}]}]))
        self.assertEqual(r['status'],'complete_page');self.assertEqual(r['matches'][A][0]['notice_doi'],N);self.assertEqual(r['matches'][B],[])
    def test_unmatched_is_incomplete(self):
        r=extract([A,B],payload([{'DOI':N,'update-to':[{'DOI':C}]}]));self.assertEqual(r['status'],'lookup_incomplete')
    def test_pagination(self):
        self.assertEqual(extract([A],payload([],1))['status'],'lookup_incomplete')
    def test_duplicate(self):
        x={'DOI':N,'update-to':[{'DOI':A}]};self.assertEqual(extract([A],payload([x,x]))['status'],'lookup_incomplete')
    def test_ambiguous_filter(self):
        with self.assertRaises(ValueError):lookup(['10.1234/a,b'])
    def test_wrong_direction(self):
        self.assertEqual(extract([A],payload([{'DOI':A,'update-to':[{'DOI':A}]}]))['status'],'lookup_incomplete')
    def test_malformed_total(self):
        with self.assertRaises(ValueError):extract([A],payload([{}],0))
    def test_429_preserves_status(self):
        with patch('crossref_batch_updates.get_json',side_effect=HTTPError('https://api.crossref.org/works',429,'Too Many Requests',{},None)):
            r=lookup([A,B])
        self.assertEqual(r['status'],'lookup_incomplete')
        self.assertEqual(r['http_status'],429)
        self.assertEqual(r['matches'],{})
if __name__=='__main__':unittest.main()
