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
核对正文表一及其分母定义。
## 可复现步骤
将表一三个计数求和，并与总样本数比较。
## 局限性
仅检查公开正文，未获得原始数据。
## 替代解释
差值可能来自舍入或不同分析样本。
## 官方更正
本次仅查阅出版商更新栏目，未检出更正。
"""

class ReviewGate(unittest.TestCase):
    def test_valid(self): self.assertEqual(inspect_text(EXAMPLE)["errors"],[])
    def test_contact(self): self.assertIn("contact_pattern_present",inspect_text(EXAMPLE+"\nuser@example.org")["errors"])
    def test_staging_status(self): self.assertIn("missing_or_nonpublic_evidence_level",inspect_text(EXAMPLE.replace("可复核观察","待核查"))["errors"])
    def test_missing_source_and_limit(self):
        r=inspect_text(EXAMPLE.replace("原始来源：https://example.org/article","").replace("局限性",""))
        self.assertIn("missing_https_source",r["errors"]);self.assertIn("missing_limitations",r["errors"])
    def test_footer_link_not_source(self):
        text=EXAMPLE.replace("原始来源：https://example.org/article","原始来源：")+"\n## 帮助\nhttps://example.org/help"
        self.assertIn("missing_https_source",inspect_text(text)["errors"])
    def test_empty_template(self):
        text=EXAMPLE.replace("核对正文表一及其分母定义。","待填").replace("将表一三个计数求和，并与总样本数比较。","").replace("仅检查公开正文，未获得原始数据。","TODO").replace("差值可能来自舍入或不同分析样本。","")
        errors=inspect_text(text)["errors"]
        self.assertTrue({"missing_scope","missing_reproduction","missing_limitations","missing_alternative"} <= set(errors))
    def test_nested_sources(self):
        text=EXAMPLE.replace("- 原始来源：https://example.org/article","- **原始来源链接**:\n  - 正文：https://example.org/article")
        self.assertEqual(inspect_text(text)["errors"],[])
    def test_official_record_without_experiment(self):
        text=EXAMPLE.replace("可复核观察","官方记录").replace("## 可复现步骤\n将表一三个计数求和，并与总样本数比较。\n","").replace("核对正文表一及其分母定义。","对照出版社正式更正和原文 DOI。").replace("本次仅查阅出版商更新栏目，未检出更正。","出版社发布正式通知，补充遗漏资助信息。")
        self.assertEqual(inspect_text(text)["errors"],[])
        self.assertIn("missing_notice_check",inspect_text(text.replace("出版社发布正式通知，补充遗漏资助信息。","待填"))["errors"])
    def test_fenced_example_not_evidence(self):
        text=EXAMPLE.replace("- 原始来源：https://example.org/article","- 原始来源：\n```markdown\n- 原始来源：https://example.org/article\n```")
        self.assertIn("missing_https_source",inspect_text(text)["errors"])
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
