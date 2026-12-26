import json
from pathlib import Path
import tempfile
import unittest
from scripts.doi_queue import normalize, queue


class QueueTests(unittest.TestCase):
    def fixture(self, publications, excluded=()):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            (p/'school.json').write_text(json.dumps({'people':[{'person_id':'never-output', 'publications':publications}]}))
            return queue(p, excluded)

    def test_normalization(self):
        self.assertEqual(normalize('https://DOI.org/10.1234/A%2FB'), '10.1234/a/b')
        self.assertIsNone(normalize('https://example.org/10.1234/a'))
        self.assertIsNone(normalize('https://doi.org/10.1234/a?tracking=1'))
        self.assertIsNone(normalize('10.1234/a', False))

    def test_only_explicit_identifiers(self):
        result = self.fixture([{'title':'10.1234/a'}, {'discovery_doi':'10.1234/b'}, {'url':'https://doi.org/10.1234/c'}])
        self.assertEqual(result['dois'], ['10.1234/c'])
        self.assertEqual(result['metrics']['no_explicit_doi'], 2)

    def test_no_conflict_promotion(self):
        result=self.fixture([{'doi':'10.1234/a','doi_as_source':'10.1234/b'}])
        self.assertEqual(result['dois'], [])
        self.assertEqual(result['metrics']['conflicting_doi_fields'],1)

    def test_dedup_exclude_no_identity(self):
        result=self.fixture([{'doi':'10.1234/A','url':'https://doi.org/10.1234/a'}, {'doi':'10.1234/a'}, {'doi_as_listed':'10.1234/b'}], ['10.1234/A'])
        self.assertEqual(result['dois'], ['10.1234/b'])
        self.assertEqual(result['metrics']['unique_dois'],2)
        self.assertNotIn('never-output',json.dumps(result))

    def test_empty_directory_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError): queue(Path(folder))
