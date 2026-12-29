import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from crossref_lookup import summarize,normalize,reverse_candidates,reverse_lookup,screen,retry_after_seconds
from unittest.mock import patch
from urllib.error import URLError, HTTPError

class TestMetadata(unittest.TestCase):
    def test_retry_after_header_seconds_and_http_date(self):
        from datetime import datetime, timezone
        from email.message import Message
        hdr=Message()
        error=HTTPError("https://api.crossref.org/works",429,"rate",hdr,None)
        hdr["Retry-After"]="7200"
        self.assertEqual(retry_after_seconds(error),7200)
        hdr.replace_header("Retry-After","Sat, 26 Dec 2026 02:00:00 GMT")
        self.assertEqual(retry_after_seconds(error,datetime(2026,12,26,tzinfo=timezone.utc)),7200)
        hdr.replace_header("Retry-After","bogus")
        self.assertIsNone(retry_after_seconds(error))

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

class ReverseTests(unittest.TestCase):
    def test_match_only_real_edges_and_dedupe(self):
        original="10.1234/original"
        payload={"message":{"total-results":5,"items":[
          {"DOI":"10.1234/notice","update-to":[{"DOI":original,"type":"correction"}]},
          {"DOI":"10.1234/other","update-to":[{"DOI":"10.1234/wrong","type":"retraction"}]},
          {"DOI":"10.1234/NOTICE","update-to":[{"DOI":original.upper(),"type":"correction"},{"DOI":"10.1234/unrelated"}]},
          {"DOI":"10.1234/title","title":["Correction"]},
          {"DOI":"10.1234/multi","update-to":[{"DOI":"10.1234/unrelated"},{"DOI":original,"type":"correction"}]}
        ]}}
        result=reverse_candidates(original,payload)
        self.assertEqual([x["notice_doi"] for x in result["notice_candidates"]],["10.1234/notice","10.1234/multi"])
        self.assertEqual(result["unmatched"],2)
        self.assertEqual(result["status"],"incomplete_page")
        self.assertEqual(result["duplicates"],1)
        self.assertEqual(len(result["notice_candidates"][0]["matching_edges"]),1)
    def test_malformed_page_overcount(self):
        with self.assertRaises(ValueError):reverse_candidates("10.1234/a",{"message":{"total-results":0,"items":[{"DOI":"10.1234/b"}]}})
    def test_duplicate_exact_notice_not_complete(self):
        item={"DOI":"10.1234/b","update-to":[{"DOI":"10.1234/a"}]}
        r=reverse_candidates("10.1234/a",{"message":{"total-results":2,"items":[item,item]}})
        self.assertEqual(r["status"],"incomplete_page")
        self.assertEqual(len(r["notice_candidates"]),1)
    def test_truncated_page(self):
        r=reverse_candidates("10.1234/a",{"message":{"total-results":1000,"items":[]}})
        self.assertEqual(r["status"],"incomplete_page")
    def test_lookup_failure_is_not_clearance(self):
        with patch("crossref_lookup.get_json",side_effect=URLError("test")):
            r=reverse_lookup("10.1234/a")
        self.assertEqual(r["status"],"lookup_incomplete")
    def test_routing_and_reverse_target(self):
        with patch("crossref_lookup.get_json",return_value={"message":{"total-results":1,"items":[{"DOI":"10.1234/c","update-to":[{"DOI":"10.1234/a","type":"correction"}]}]}}) as get:
            r=reverse_lookup("10.1234/a")
        self.assertIn("filter=updates%3A10.1234%2Fa",get.call_args.args[0])
        self.assertEqual(r["notice_candidates"][0]["notice_doi"],"10.1234/c")
    def test_metadata_and_reverse_separate(self):
        with patch("crossref_lookup.lookup",side_effect=URLError("test")),patch("crossref_lookup.reverse_lookup") as reverse:
            r=screen("10.1234/a")
        self.assertEqual(r["metadata"]["status"],"lookup_incomplete")
        self.assertEqual(r["reverse"]["status"],"not_attempted_after_metadata_failure")
        reverse.assert_not_called()
    def test_rate_limited_original_does_not_issue_reverse(self):
        err=HTTPError("https://api.crossref.org/works/example",429,"Too Many Requests",{},None)
        with patch("crossref_lookup.lookup",side_effect=err),patch("crossref_lookup.reverse_lookup") as reverse:
            r=screen("10.1234/a")
        self.assertEqual(r["metadata"]["http_status"],429)
        self.assertEqual(r["reverse"]["status"],"not_attempted_after_metadata_failure")
        reverse.assert_not_called()
    def test_success_pairs_requests_with_spacing(self):
        with patch("crossref_lookup.lookup",return_value={"doi":"10.1234/a"}),patch("crossref_lookup.reverse_lookup",return_value={"status":"complete_page"}) as reverse,patch("crossref_lookup.time.sleep") as pause:
            r=screen("10.1234/a")
        pause.assert_called_once_with(1)
        reverse.assert_called_once_with("10.1234/a")
        self.assertEqual(r["reverse"]["status"],"complete_page")
