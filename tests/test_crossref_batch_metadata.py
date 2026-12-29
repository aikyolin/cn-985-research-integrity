import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from crossref_batch_metadata import extract,lookup
A='10.1234/a';B='10.1234/b'
def row(d):return {'DOI':d,'title':['Example'],'author':[{'name':'Excluded'}]}
def payload(*rows,total=None):return {'message':{'items':list(rows),'total-results':len(rows) if total is None else total}}
class Tests(unittest.TestCase):
    def test_exact(self):
        r=extract([A,B],payload(row(B),row(A.upper())))
        self.assertEqual(r['status'],'complete_exact_coverage')
        self.assertNotIn('author',r['records'][A])
    def test_duplicate(self):
        r=extract([A,B],payload(row(A),row(A)))
        self.assertEqual(r['status'],'lookup_incomplete');self.assertEqual(r['duplicates'],1)
    def test_unmatched(self):
        self.assertEqual(extract([A],payload(row(A),row(B)))['status'],'lookup_incomplete')
    def test_limited(self):
        self.assertEqual(extract([A],payload(row(A),total=2))['status'],'lookup_incomplete')
    def test_missing(self):
        self.assertEqual(extract([A,B],payload(row(A)))['missing'],[B])
    def test_invalid(self):
        with self.assertRaises(ValueError):extract([A],payload(row(A),total=0))
        with self.assertRaises(ValueError):lookup(['10.1234/a,b'])
