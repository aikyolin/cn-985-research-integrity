import json
import tempfile
import unittest
from pathlib import Path
from title_doi_candidates import candidates,exact_match,title_key,run
from unittest.mock import patch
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

    def test_429_stops_with_precise_resume_offset(self):
        work={'title':'An Example Title','year':2024,'type':'journal_article'}
        with tempfile.TemporaryDirectory() as t:
            p=Path(t); (p/'school.json').write_text(json.dumps({'people':[{'publications':[work,dict(work,title='Next example title')]}]}))
            with patch('title_doi_candidates.lookup',return_value={'status':'lookup_incomplete','dois':[],'error_type':'HTTPError','http_status':429}) as get:
                r=run(p,2,0,p/'output.json')
            get.assert_called_once()
            self.assertEqual(r['next_offset'],0)
            self.assertEqual(r['failure']['http_status'],429)
