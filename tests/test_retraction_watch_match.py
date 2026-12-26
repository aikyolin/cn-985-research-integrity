import csv
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from retraction_watch_match import match

class TestMatch(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'rw.csv'
    def write(self,rows):
        with self.path.open('w',encoding='utf-8',newline='') as f:
            w=csv.writer(f)
            w.writerow(['Record ID','OriginalPaperDOI','RetractionDOI','RetractionNature','RetractionDate','Author','Reason'])
            w.writerows(rows)
    def test_exact_match_and_minimization(self):
        self.write([['1','https://doi.org/10.1000/ABC','10.2000/notice','Correction','2025-01-01','ignored','ignored'],
                    ['2','10.1000/abcd','10.2000/other','Retraction','2025-01-01','ignored','ignored']])
        r=match(self.path,['10.1000/abc','10.1000/x'])
        self.assertEqual(r['metrics']['matched_unique_dois'],1)
        self.assertEqual(r['metrics']['unmatched_candidate_dois'],1)
        self.assertNotIn('Author',r['matches'][0])
        self.assertNotIn('Reason',r['matches'][0])
        self.assertEqual(r['matches'][0]['notice_type_as_listed'],'Correction')
    def test_keep_missing_notice_distinct(self):
        row=['1','10.1000/abc','Unavailable','Expression of concern','2025-01-01','x','y']
        self.write([row,row,['2','10.1000/abc','','Reinstatement','2025-03-01','x','y'],
                    ['3','Unavailable','10.1000/abc','Retraction','2025-03-01','x','y']])
        r=match(self.path,['10.1000/abc'])
        self.assertEqual(r['metrics']['duplicate_exact_matches'],1)
        self.assertEqual(r['metrics']['matching_rows_without_notice_doi'],3)
        self.assertEqual(r['metrics']['original_doi_missing_or_invalid'],1)
        self.assertEqual(len(r['matches']),2)
    def test_invalid_schema(self):
        self.path.write_text('x,y\na,b\n')
        with self.assertRaises(ValueError):match(self.path,['10.1000/a'])
    def test_empty(self):
        self.write([])
        with self.assertRaises(ValueError):match(self.path,['10.1000/a'])
if __name__=='__main__':unittest.main()
