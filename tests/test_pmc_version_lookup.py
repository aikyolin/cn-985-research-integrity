import json,unittest
from urllib.error import URLError
from pmc_version_lookup import lookup,prefixes,inspect
P="PMC123"
D="10.1234/test"
def listing(values="",truncated="false"):
    return f'<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><Prefix>{P}.</Prefix><IsTruncated>{truncated}</IsTruncated>{values}</ListBucketResult>'.encode()
def entry(i):return f'<CommonPrefixes><Prefix>{P}.{i}/</Prefix></CommonPrefixes>'
def meta(i=1,ms=False,doi=D,**kw):
    return dict(pmcid=P,version=i,is_manuscript=ms,is_retracted=False,doi=doi,license_code="CC BY",pdf_url=None,xml_url=None)|kw
class TestPMC(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(prefixes(P,listing(entry(1)+entry(2))),[P+".1",P+".2"])
    def test_truncated(self):
        with self.assertRaises(ValueError):prefixes(P,listing(entry(1),"true"))
    def test_prefix_mismatch(self):
        with self.assertRaises(ValueError):prefixes(P,listing(entry(1).replace(P,"PMC124")))
    def test_manuscript_not_higher_version(self):
        seq=iter([listing(entry(1)+entry(2)),json.dumps(meta()).encode(),json.dumps(meta(2,True)).encode()])
        r=lookup(P,D,get=lambda _:next(seq),pause=lambda _:None)
        self.assertEqual([v["status"] for v in r["versions"]],["publisher_comparison_required","hold_for_review"])
    def test_mismatch(self):
        self.assertEqual(inspect(P,D,P+".1",meta(doi="10.1234/other"))["status"],"hold_for_review")
    def test_retracted(self):
        self.assertEqual(inspect(P,D,P+".1",meta(is_retracted=True))["status"],"hold_for_review")
    def test_untrusted_artifact(self):
        with self.assertRaises(ValueError):inspect(P,D,P+".1",meta(pdf_url="https://example.org/test.pdf"))
    def test_checked_artifact(self):
        u=f"s3://pmc-oa-opendata/{P}.1/{P}.1.pdf?md5={'a'*32}"
        self.assertTrue(inspect(P,D,P+".1",meta(pdf_url=u))["pdf_url"].startswith("https://pmc-oa-opendata.s3.amazonaws.com/"))
    def test_fail(self):
        def bad(_):raise URLError("timeout")
        self.assertEqual(lookup(P,D,get=bad)["status"],"lookup_incomplete")
    def test_missing(self):
        r=lookup(P,D,get=lambda _:listing(),pause=lambda _:None)
        self.assertEqual(r["versions"],[])
        self.assertEqual(r["status"],"metadata_lookup_complete")
if __name__=="__main__":unittest.main()
