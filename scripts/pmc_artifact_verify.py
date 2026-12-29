"""Verify locally obtained, licensed PMC artifact against an exact archive locator.

No network, copying, content parsing, or allegation. MD5 matches the archived
object; SHA-256 records the local bytes. Publisher comparison remains mandatory.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from pmc_version_lookup import BASE, PMCID

def verify(path, locator, expected_prefix):
    if not re.fullmatch(r"PMC[1-9][0-9]{0,12}\.[1-9][0-9]*", expected_prefix):
        raise ValueError("Require exact versioned prefix")
    if not isinstance(locator,str):
        raise ValueError("Missing artifact locator")
    url=urlsplit(locator)
    expected=rf"/{re.escape(expected_prefix)}/{re.escape(expected_prefix)}\.(pdf|xml)"
    if (url.scheme!="https" or url.netloc!=urlsplit(BASE).netloc
            or not re.fullmatch(expected,url.path) or url.fragment
            or not re.fullmatch(r"md5=[0-9a-fA-F]{32}",url.query)):
        raise ValueError("Unexpected artifact locator")
    if not path.is_file() or path.is_symlink():
        raise ValueError("Require local regular file")
    md5=hashlib.md5(usedforsecurity=False);sha=hashlib.sha256();size=0
    with path.open("rb") as f:
        first=f.read(1024)
        if not first:
            raise ValueError("Empty file")
        if url.path.endswith(".pdf") and not first.startswith(b"%PDF-"):
            raise ValueError("Not a PDF header")
        if url.path.endswith(".xml") and not first.lstrip(b"\xef\xbb\xbf \r\n\t").startswith(b"<"):
            raise ValueError("Not an XML header")
        md5.update(first);sha.update(first);size+=len(first)
        for data in iter(lambda:f.read(1<<20),b""):
            md5.update(data);sha.update(data);size+=len(data)
    ok=md5.hexdigest()==url.query[4:].lower()
    return dict(prefix=expected_prefix,bytes=size,sha256=sha.hexdigest(),archive_md5_matches=ok,
                status="local_archive_bytes_match" if ok else "archive_bytes_mismatch",
                limits="No claim of publisher-version identity, licensing clearance, validity, or misconduct.")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file",type=Path);p.add_argument("locator");p.add_argument("version");a=p.parse_args()
    result=verify(a.file,a.locator,a.version)
    print(json.dumps(result,indent=2))
    return 0 if result["archive_md5_matches"] else 2
if __name__=="__main__":raise SystemExit(main())
