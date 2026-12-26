import json
import tempfile
import unittest
from pathlib import Path
from title_doi_candidates import candidates,exact_match,title_key
C=('an example title',2024,'journal-article')
def row(doi='10.1234/a',title='An Example Title.',year=2024,typ='journal-article'):
    return {'DOI':doi,'title':[title],'published':{'date-parts':[[year]]},'type':typ}
def payload(*rows):
    return {'message':{'items':list(rows),'total-results':len(rows)}}
class Tests(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(exact_match(C,payload(row()))['dois'],['10.1234/a'])
    def test_no_guesses(self):
        self.assertEqual(exact_match(C,payload(row(title='Example Title'),row(year=2023),row(typ='posted-content')))['status'],'no_exact_match_returned')
    def test_ambiguity(self):
        self.assertEqual(exact_match(C,payload(row(),row('10.1234/b')))['status'],'ambiguous')
    def test_duplicate(self):
        self.assertEqual(exact_match(C,payload(row(),row('10.1234/A')))['dois'],['10.1234/a'])
    def test_invalid_result(self):
        with self.assertRaises(ValueError):exact_match(C,{'message':{'items':[row()],'total-results':0}})
    def test_candidates(self):
        work={'title':'An Example Title','year':2024,'type':'journal_article'}
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'school.json').write_text(json.dumps({'people':[{'name':'test','publications':[work,work,dict(work,doi='10.1234/a'),dict(work,title='Contact me@example.com'),dict(work,type='book')]}]}))
            self.assertEqual(candidates(p),[C])
