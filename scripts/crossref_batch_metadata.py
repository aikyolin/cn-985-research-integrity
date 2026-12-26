"""Verify bounded DOI metadata requests; only local bibliographic evidence."""
import argparse,json
from pathlib import Path
from urllib.parse import urlencode
from urllib.error import URLError
from crossref_lookup import normalize,get_json

def extract(originals,payload):
    ids={normalize(x) for x in originals}
    m=payload['message'];rows=m['items'];total=m['total-results']
    if type(total) is not int or total<0 or not isinstance(rows,list) or len(rows)>total:
        raise ValueError('Malformed Crossref results')
    records={};unmatched=duplicates=0
    for row in rows:
        try:d=normalize(row['DOI'])
        except (ValueError,KeyError,TypeError,AttributeError):
            unmatched+=1;continue
        if d not in ids:unmatched+=1;continue
        if d in records:duplicates+=1;continue
        records[d]={k:row[k] for k in ('title','type','published','update-to') if k in row}
    missing=sorted(ids-set(records))
    return {'status':'complete_exact_coverage' if not (missing or unmatched or duplicates) and len(rows)==total else 'lookup_incomplete',
            'input_count':len(ids),'total_results':total,'returned':len(rows),'matched_count':len(records),
            'unmatched':unmatched,'duplicates':duplicates,'missing':missing,'records':records,
            'limits':'Metadata coverage only; publisher version and author linkage require review. No update-to field is not evidence of no corrections.'}

def lookup(originals):
    ids=sorted({normalize(x) for x in originals})
    if not 1<=len(ids)<=20 or any(',' in d for d in ids):raise ValueError('Require 1–20 unique DOI values without commas')
    q=urlencode({'filter':','.join('doi:'+d for d in ids),'rows':20,'select':'DOI,title,type,published,update-to'})
    if len(q)>6000:raise ValueError('Query too long')
    try:return extract(ids,get_json('https://api.crossref.org/works?'+q))
    except (URLError,TimeoutError,ValueError,TypeError,KeyError,AttributeError) as e:
        return {'status':'lookup_incomplete','input_count':len(ids),'error_type':type(e).__name__,'http_status':getattr(e,'code',None),'matched_count':0,'records':{}}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('dois',nargs='+');p.add_argument('--local-output',required=True,type=Path);a=p.parse_args()
    if a.local_output.resolve().is_relative_to(Path(__file__).resolve().parents[1]):p.error('Output must stay outside repository')
    r=lookup(a.dois)
    with a.local_output.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False,indent=2);f.write('\n')
    print(json.dumps({k:v for k,v in r.items() if k not in ('records','missing')}))
