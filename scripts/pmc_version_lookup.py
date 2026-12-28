"""Bounded, exact-PMCID lookup from official NLM open data. Metadata only."""
import argparse
import json
import re
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen
from urllib.error import URLError
from xml.etree import ElementTree as ET
from crossref_lookup import normalize

BASE = "https://pmc-oa-opendata.s3.amazonaws.com"
NS = {"s": "http://s3.amazonaws.com/doc/2006-03-01/"}
PMCID = re.compile(r"PMC[1-9][0-9]{0,12}\Z")
MAX_VERSIONS = 10
MAX_BYTES = 2*1024*1024

def prefixes(pmcid, raw):
    if not PMCID.fullmatch(pmcid):
        raise ValueError("Require exact PMCID")
    root=ET.fromstring(raw)
    if root.tag != "{"+NS["s"]+"}ListBucketResult" or root.findtext("s:Prefix",namespaces=NS)!=pmcid+".":
        raise ValueError("Unexpected bucket listing")
    if root.findtext("s:IsTruncated",namespaces=NS)!="false":
        raise ValueError("Incomplete prefix listing")
    values=[x.text for x in root.findall("s:CommonPrefixes/s:Prefix",NS)]
    if len(values)>MAX_VERSIONS or len(set(values))!=len(values) or any(not isinstance(x,str) or not re.fullmatch(re.escape(pmcid)+r"\.[1-9][0-9]*/",x) for x in values):
        raise ValueError("Unexpected version prefix")
    return [v[:-1] for v in values]

def artifact(value, prefix, ext):
    if value is None:
        return None
    p=urlsplit(value)
    expected="/"+prefix+"/"+prefix+"."+ext
    if p.scheme!="s3" or p.netloc!="pmc-oa-opendata" or p.path!=expected or p.fragment or not re.fullmatch(r"md5=[0-9a-fA-F]{32}",p.query):
        raise ValueError("Unexpected artifact locator")
    return BASE+p.path+"?"+p.query

def inspect(pmcid, expected_doi, prefix, meta):
    expected=normalize(expected_doi)
    if meta.get("pmcid")!=pmcid or type(meta.get("version")) is not int or prefix!=f"{pmcid}.{meta['version']}":
        raise ValueError("Metadata identity mismatch")
    doi=meta.get("doi")
    state=meta.get("is_manuscript")
    if type(state) is not bool:
        raise ValueError("Unknown manuscript flag")
    retracted=meta.get("is_retracted")
    if type(retracted) is not bool:
        raise ValueError("Unknown archive retraction flag")
    doi_matches=isinstance(doi,str) and normalize(doi)==expected
    license_code=meta.get("license_code")
    if not isinstance(license_code,str) or not license_code.strip():
        raise ValueError("Unknown license")
    # DOI mismatch, manuscript, or archive retraction flag prevents candidate promotion.
    status=("publisher_comparison_required" if doi_matches and not state and not retracted
            else "hold_for_review")
    return dict(prefix=prefix,doi_matches=doi_matches,is_manuscript=state,is_retracted=retracted,
                license_code=license_code,status=status,
                pdf_url=artifact(meta.get("pdf_url"),prefix,"pdf"),
                xml_url=artifact(meta.get("xml_url"),prefix,"xml"))

def fetch(url):
    with urlopen(url,timeout=15) as r:
        p=urlsplit(r.geturl())
        if p.scheme!="https" or p.netloc!="pmc-oa-opendata.s3.amazonaws.com":
            raise ValueError("Unexpected redirect")
        raw=r.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError("Oversized response")
    return raw

def lookup(pmcid, expected_doi, get=fetch, pause=time.sleep):
    if not PMCID.fullmatch(pmcid):
        raise ValueError("Require exact PMCID")
    doi=normalize(expected_doi)
    out=dict(pmcid=pmcid,expected_doi=doi,source="NIH NLM NCBI PMC Article Datasets on AWS",
             source_url="https://registry.opendata.aws/ncbi-pmc",versions=[],
             limits="Metadata is not publisher-version proof; inspect license, exact evidence and publisher before use. No automatic downloads or review conclusions.")
    try:
        versions=prefixes(pmcid,get(BASE+"/?"+urlencode({"list-type":2,"prefix":pmcid+".","delimiter":"/"})))
        for prefix in versions:
            pause(1)
            meta=json.loads(get(BASE+"/metadata/"+prefix+".json"))
            out["versions"].append(inspect(pmcid,doi,prefix,meta))
        out["status"]="metadata_lookup_complete"
    except (URLError,TimeoutError,ValueError,TypeError,KeyError,AttributeError,ET.ParseError) as e:
        out.update(status="lookup_incomplete",error_type=type(e).__name__,http_status=getattr(e,"code",None))
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pmcid");p.add_argument("doi");p.add_argument("--local-output",type=Path,required=True);a=p.parse_args()
    if a.local_output.resolve().is_relative_to(Path(__file__).resolve().parents[1]):p.error("Output must stay outside repository")
    result=lookup(a.pmcid,a.doi)
    with a.local_output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2);f.write("\n")
    print(json.dumps(dict(status=result["status"],versions=len(result["versions"]),candidates=sum(v["status"]=="publisher_comparison_required" for v in result["versions"]))))
