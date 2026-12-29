"""Read public Crossref metadata for one DOI; no publication or misconduct inference."""
import argparse
import datetime
import json
import re
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from email.utils import parsedate_to_datetime
import time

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

def get_json(url):
    with urlopen(Request(url,headers={"User-Agent":"AcademicAtlasIntegrity/1.0 (metadata research)"}),timeout=20) as r:
        data=r.read(2_000_001)
        if len(data)>2_000_000:raise ValueError("Oversized response")
    return json.loads(data)

def lookup(doi):
    doi=normalize(doi)
    return summarize(doi,get_json("https://api.crossref.org/works/"+quote(doi,safe="/")))

def reverse_candidates(original, payload):
    """Select only explicit matching update-to edges; never infer from title."""
    original=normalize(original)
    m=payload["message"]
    items=m["items"]
    total=m["total-results"]
    if not isinstance(items,list) or type(total) is not int or total<0 or len(items)>total:
        raise ValueError("Unexpected reverse result shape")
    candidates={}
    unmatched=0
    duplicates=0
    seen=set()
    for row in items:
        try: notice=normalize(row["DOI"])
        except (ValueError,KeyError,TypeError,AttributeError):
            unmatched+=1
            continue
        if notice in seen:duplicates+=1
        seen.add(notice)
        matches=[]
        for edge in row.get("update-to",[]):
            try: target=normalize(edge["DOI"])
            except (ValueError,KeyError,TypeError,AttributeError): continue
            if target==original:
                normalized={k:edge[k] for k in ("type","label","source","updated") if k in edge}
                normalized["DOI"]=target
                if normalized not in matches:matches.append(normalized)
        if matches and notice!=original:
            record=candidates.setdefault(notice,{"notice_doi":notice,"title":row.get("title",[]),
                   "published":row.get("published"),"matching_edges":[],
                   "verification":"publisher_confirmation_required"})
            for edge in matches:
                if edge not in record["matching_edges"]:record["matching_edges"].append(edge)
        else: unmatched+=1
    return {"original_doi":original,"query_source":"crossref_reverse_updates_filter",
            "total_results":total,"returned":len(items),"unmatched":unmatched,"duplicates":duplicates,
            "status":"complete_page" if len(items)==total and not unmatched and not duplicates else "incomplete_page",
            "notice_candidates":list(candidates.values()),
            "interpretation":"No returned notice is not proof of absence; publisher verification required."}

def retry_after_seconds(exc, now=None):
    """Preserve provider Retry-After; invalid values fall back to caller policy."""
    if not isinstance(exc, HTTPError) or not exc.headers:
        return None
    raw = exc.headers.get("Retry-After")
    if raw is None:
        return None
    try:
        if raw.isdecimal():
            return int(raw)
        then = parsedate_to_datetime(raw)
        if then.tzinfo is None:
            return None
        now = now or datetime.datetime.now(datetime.timezone.utc)
        return max(0, int((then-now).total_seconds() + 0.999999))
    except (ValueError, TypeError, OverflowError):
        return None

def reverse_lookup(doi):
    doi=normalize(doi)
    url="https://api.crossref.org/works?"+urlencode({"filter":"updates:"+doi,"rows":100,
             "select":"DOI,title,update-to,published,URL"})
    try:
        return reverse_candidates(doi,get_json(url))
    except (URLError, TimeoutError, ValueError, TypeError, KeyError) as exc:
        return {"original_doi":doi,"query_source":"crossref_reverse_updates_filter",
                "status":"lookup_incomplete","error_type":type(exc).__name__,
                "http_status":getattr(exc,"code",None),"retry_after_seconds":retry_after_seconds(exc),"notice_candidates":[],"interpretation":"Lookup failed; no conclusion about notices."}

def screen(doi):
    doi=normalize(doi)
    try: metadata={"status":"retrieved","record":lookup(doi)}
    except (URLError, TimeoutError, ValueError, TypeError, KeyError) as exc:
        metadata={"status":"lookup_incomplete","error_type":type(exc).__name__,"http_status":getattr(exc,"code",None),"retry_after_seconds":retry_after_seconds(exc)}
    # Do not issue a second request after a failed original DOI request.
    if metadata["status"] != "retrieved":
        reverse={"status":"not_attempted_after_metadata_failure","notice_candidates":[],
                 "interpretation":"Original metadata request failed; reverse lookup deferred."}
    else:
        time.sleep(1)
        reverse=reverse_lookup(doi)
    return {"doi":doi,"metadata":metadata,"reverse":reverse,
            "status":"metadata_screening_not_misconduct_finding"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("doi",nargs="*")
    p.add_argument("--reverse",action="store_true",help="Discover notices updating original DOI")
    p.add_argument("--screen",action="store_true",help="Embedded metadata and reverse discovery")
    args=p.parse_args()
    if not args.doi:p.error("Supply at least one DOI")
    if len(args.doi)>50:p.error("At most 50 unique DOIs per run")
    inputs=list(dict.fromkeys(normalize(x) for x in args.doi))
    fn=screen if args.screen else reverse_lookup if args.reverse else lookup
    results=[]
    for idx,doi in enumerate(inputs):
        if idx:time.sleep(1)
        result=fn(doi)
        results.append(result)
        if (result.get("status")=="lookup_incomplete" or result.get("metadata",{}).get("status")=="lookup_incomplete" or result.get("reverse",{}).get("status")=="lookup_incomplete"):
            break
    print(json.dumps(results[0] if len(results)==1 else results,ensure_ascii=False,indent=2))
