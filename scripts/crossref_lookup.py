"""Read public Crossref metadata for one DOI; no publication or misconduct inference."""
import argparse
import datetime
import json
import re
from urllib.parse import quote
from urllib.request import Request, urlopen

DOI=re.compile(r"10\.\d{4,9}/[^\s]+\Z", re.I)

def normalize(doi):
    doi=doi.strip().removeprefix("https://doi.org/").lower()
    if len(doi)>512 or not DOI.fullmatch(doi):
        raise ValueError("Invalid DOI")
    return doi

def summarize(doi, payload):
    doi=normalize(doi)
    rec=payload["message"]
    if normalize(rec["DOI"])!=doi:
        raise ValueError("Unexpected DOI in response")
    def update(r):
        return {k:r[k] for k in ("DOI","type","label","source","updated") if k in r}
    return {"doi":doi,"title":rec.get("title",[]),"journal":rec.get("container-title",[]),
        "published":rec.get("published"),"url":rec.get("URL"),
        "updates_disclosed":[update(r) for r in rec.get("update-to",[])],
        "updated_by_disclosed":[update(r) for r in rec.get("updated-by",[])],
        "update_policy":rec.get("update-policy"),
        "retrieved_at":datetime.date.today().isoformat(),
        "status":"metadata_only_no_misconduct_inference"}

def lookup(doi):
    doi=normalize(doi)
    url="https://api.crossref.org/works/"+quote(doi,safe="/")
    with urlopen(Request(url,headers={"User-Agent":"AcademicAtlasIntegrity/1.0 (metadata research)"}),timeout=20) as r:
        data=r.read(2_000_001)
        if len(data)>2_000_000:raise ValueError("Oversized response")
    return summarize(doi,json.loads(data))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("doi")
    print(json.dumps(lookup(p.parse_args().doi),ensure_ascii=False,indent=2))
