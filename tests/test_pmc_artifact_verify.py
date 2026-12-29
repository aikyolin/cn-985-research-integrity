import hashlib,tempfile,unittest
from pathlib import Path
from pmc_artifact_verify import verify
P="PMC123.1";BASE="https://pmc-oa-opendata.s3.amazonaws.com";RAW=b"%PDF-1.7\nfixture"
def locator(raw=RAW,kind="pdf"):
    return f"{BASE}/{P}/{P}.{kind}?md5={hashlib.md5(raw,usedforsecurity=False).hexdigest()}"
class TestArtifact(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"test.pdf";self.path.write_bytes(RAW)
    def test_match(self):
        r=verify(self.path,locator(),P)
        self.assertTrue(r["archive_md5_matches"])
        self.assertEqual(r["sha256"],hashlib.sha256(RAW).hexdigest())
    def test_changed(self):
        self.path.write_bytes(RAW+b"bad")
        self.assertFalse(verify(self.path,locator(),P)["archive_md5_matches"])
    def test_wrong_host(self):
        with self.assertRaises(ValueError):verify(self.path,locator().replace(BASE,"https://example.com"),P)
    def test_wrong_version(self):
        with self.assertRaises(ValueError):verify(self.path,locator(),"PMC123.2")
    def test_bad_header(self):
        self.path.write_bytes(b"not PDF")
        with self.assertRaises(ValueError):verify(self.path,locator(b"not PDF"),P)
    def test_xml(self):
        raw=b"<?xml version='1.0'?><article/>";self.path.write_bytes(raw)
        self.assertTrue(verify(self.path,locator(raw,"xml"),P)["archive_md5_matches"])
if __name__=="__main__":unittest.main()
