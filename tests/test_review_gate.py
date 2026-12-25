import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parents[1]/"scripts"))
from review_gate import inspect_text,inspect_files

EXAMPLE="""# Test
- **DOI**: `10.1234/example`
- **证据层级**: `可复核观察`
- 论文版本：正式版
- 核查日期：2026-12-26
- 原始来源：https://example.org/article
## 检查范围
## 可复现步骤
## 局限性
## 替代解释
## 官方更正
"""

class ReviewGate(unittest.TestCase):
    def test_valid(self): self.assertEqual(inspect_text(EXAMPLE)["errors"],[])
    def test_contact(self): self.assertIn("contact_pattern_present",inspect_text(EXAMPLE+"\nuser@example.org")["errors"])
    def test_staging_status(self): self.assertIn("missing_or_nonpublic_evidence_level",inspect_text(EXAMPLE.replace("可复核观察","待核查"))["errors"])
    def test_missing_source_and_limit(self):
        r=inspect_text(EXAMPLE.replace("原始来源：https://example.org/article","").replace("局限性",""))
        self.assertIn("missing_https_source",r["errors"]);self.assertIn("missing_limitations",r["errors"])
    def test_duplicate(self):
        with tempfile.TemporaryDirectory() as directory:
            files=[Path(directory)/s for s in ("a.md","b.md")]
            for f in files: f.write_text(EXAMPLE,encoding="utf-8")
            r=inspect_files(files);self.assertEqual(r["passing"],0)
            self.assertTrue(all("duplicate_primary_doi" in x["errors"] for x in r["records"]))
    def test_extra_primary_doi(self):
        self.assertIn("missing_or_multiple_primary_doi",inspect_text(EXAMPLE+"\n- **DOI**: `10.6666/another`")["errors"])
    def test_scope_not_factual(self): self.assertEqual(inspect_files([])["status"],"static_checks_only_not_fact_verification")

if __name__=="__main__":unittest.main()
