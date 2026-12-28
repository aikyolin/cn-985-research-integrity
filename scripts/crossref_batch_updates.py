"""Bounded Crossref OR-filter batch lookup, local discovery only."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.error import URLError
from crossref_lookup import normalize,get_json

def extract(originals,payload):
    queries={normalize(d) for d in originals}
    m=payload['message'];items=m['items'];total=m['total-results']
    if type(total) is not int or total<0 or not isinstance(items,list) or len(items)>total:
        raise ValueError('Unexpected response shape')
    by={d:[] for d in sorted(queries)}; unmatched=0; seen=set()
    for row in items:
        try: notice=normalize(row['DOI'])
        except (ValueError,KeyError,TypeError,AttributeError):
            unmatched+=1;continue
        if notice in seen:unmatched+=1;continue
        seen.add(notice)
        found=False
        for edge in row.get('update-to',[]):
            try: original=normalize(edge['DOI'])
            except (ValueError,KeyError,TypeError,AttributeError):continue
            if original in queries and original!=notice:
                record={'notice_doi':notice,'original_doi':original,
                        'type':edge.get('type'),'source':edge.get('source'),
                        'updated':edge.get('updated'),'status':'publisher_confirmation_required'}
                if record not in by[original]:by[original].append(record)
                found=True
        if not found:unmatched+=1
    return {'status':'complete_page' if len(items)==total and not unmatched else 'lookup_incomplete',
            'input_count':len(queries),'total_results':total,'returned':len(items),'unmatched':unmatched,
            'matches':by,'limits':'No match is not proof of no updates; metadata is not a misconduct finding.'}

def lookup(originals):
    ids=sorted({normalize(d) for d in originals})
    if not 1<=len(ids)<=20:raise ValueError('Require 1–20 unique DOIs')
    if any(',' in d for d in ids):raise ValueError('Comma DOI unsupported by combined filter; use singleton lookup')
    q=urlencode({'filter':','.join('updates:'+d for d in ids),'rows':100,'select':'DOI,update-to'})
    if len(q)>6000:raise ValueError('Filter URL too long')
    try:return extract(ids,get_json('https://api.crossref.org/works?'+q))
    except (URLError,TimeoutError,ValueError,TypeError,KeyError) as exc:
        return {'status':'lookup_incomplete','input_count':len(ids),'error_type':type(exc).__name__,'http_status':getattr(exc,'code',None),'matches':{}}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('dois',nargs='+');p.add_argument('--local-output',type=Path,required=True)
    args=p.parse_args();root=Path(__file__).resolve().parents[1]
    if args.local_output.resolve().is_relative_to(root):p.error('Output must stay outside repo')
    result=lookup(args.dois)
    with args.local_output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2);f.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k!='matches'}))
if __name__=='__main__':main()
