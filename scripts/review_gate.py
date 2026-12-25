"""Static checks only. Never run contribution content or infer paper misconduct."""
import argparse
import json
import re
from pathlib import Path

DOI_FIELD = re.compile(r"^\s*[-*]\s*\*\*DOI\*\*\s*[:：]\s*`(10\.\d{4,9}/[^\s`]+)`", re.I | re.M)
EMAIL = re.compile(r"(?<![\w.+-])[\w.%+-]+@[\w.-]+\.[A-Za-z]{2,}(?![\w.-])")
LEVEL = re.compile(r"^\s*[-*]\s*\*\*(?:证据等级(?:\s*\([^\n]*\))?|证据层级|审查状态)\*\*\s*[:：]\s*`?([^\n`]+)", re.M)
PUBLISHABLE = {"官方记录", "可复核观察", "已核实客观观察", "已排除疑点"}
URL = re.compile(r"https://[^\s<>\x60]+")
MARKERS = {
    "missing_version": ("论文版本",),
    "missing_review_date": ("核查日期", "审查日期"),
    "missing_sources": ("原始来源", "原文来源"),
    "missing_scope": ("核查范围", "检查范围", "审查范围"),
    "missing_reproduction": ("可复现步骤", "复现步骤", "可复核计算", "复算"),
    "missing_limitations": ("局限",),
    "missing_alternative": ("替代解释",),
    "missing_notice_check": ("官方记录", "官方更正", "勘误", "撤稿"),
}

def inspect_text(text):
    errors=[]
    dois=[m.lower() for m in DOI_FIELD.findall(text)]
    doi=dois[0] if len(dois)==1 else None
    if not doi: errors.append("missing_or_multiple_primary_doi")
    levels=LEVEL.findall(text)
    if len(levels)!=1 or levels[0].strip() not in PUBLISHABLE:
        errors.append("missing_or_nonpublic_evidence_level")
    if EMAIL.search(text): errors.append("contact_pattern_present")
    if not URL.search(text): errors.append("missing_https_source")
    for error, alternatives in MARKERS.items():
        if not any(m in text for m in alternatives): errors.append(error)
    return {"doi":doi,"errors":errors}

def inspect_files(paths):
    records=[]
    seen={}
    for path in paths:
        path=Path(path)
        if path.suffix.lower()!=".md" or path.is_symlink() or not path.is_file() or path.stat().st_size>200_000:
            records.append({"path":str(path),"doi":None,"errors":["invalid_review_file"]})
            continue
        try: result=inspect_text(path.read_text(encoding="utf-8"))
        except (OSError,UnicodeError):
            result={"doi":None,"errors":["unreadable_review_file"]}
        doi=result["doi"]
        if doi and doi in seen:
            result["errors"].append("duplicate_primary_doi")
            prior=records[seen[doi]]
            if "duplicate_primary_doi" not in prior["errors"]: prior["errors"].append("duplicate_primary_doi")
        elif doi: seen[doi]=len(records)
        records.append({"path":str(path),**result})
    return {"status":"static_checks_only_not_fact_verification",
            "checked":len(records),"passing":sum(not r["errors"] for r in records),"records":records}

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files",nargs="+",type=Path)
    args=parser.parse_args()
    report=inspect_files(args.files)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    raise SystemExit(0 if report["passing"]==report["checked"] else 1)
