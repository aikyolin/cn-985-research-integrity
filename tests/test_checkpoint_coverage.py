import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from checkpoint_coverage import summarize,digest
A='10.1234/a';B='10.1234/b';C='10.1234/c'
def rec(d,ok=True):
 return {'status':'metadata_complete','latest_result':{'doi':d,'metadata':{'status':'retrieved'},'reverse':{'status':'complete_page','unmatched':0 if ok else 1}}}
class T(unittest.TestCase):
 def test_coverage(self):
  r=summarize({'dois':[A,B]},{'version':1,'records':{A:rec(A),C:rec(C)}})
  self.assertEqual((r['queue_dois'],r['metadata_complete_records'],r['no_checkpoint_record'],r['checkpoint_only_records']),(2,1,1,1))
  self.assertIn('not necessarily never queried',r['limits'])
 def test_incomplete(self):
  r=summarize({'dois':[A,B]},{'version':1,'records':{A:rec(A,False),B:rec(B)}})
  self.assertEqual((r['metadata_complete_records'],r['incomplete_or_unproved_records']),(1,1))
 def test_wrong_doi(self):
  with self.assertRaises(ValueError):summarize({'dois':[A]},{'version':1,'records':{A:rec(B)}})
 def test_digest(self):self.assertEqual(digest([A,B]),digest([B,A]));self.assertNotEqual(digest([A]),digest([B]))
if __name__=='__main__':unittest.main()
