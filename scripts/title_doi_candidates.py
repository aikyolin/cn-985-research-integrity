"""Discover DOI candidates for title/year/type-only bibliography entries.
No author identity or quality inference; output is a private DOI-only queue.
"""
import argparse
from collections import Counter
import json
import hashlib
from pathlib import Path
import re
import time
import unicodedata
from urllib.parse import urlencode
from urllib.error import URLError, HTTPError
from doi_queue import normalize, DOI_FIELDS, URL_FIELDS, queue
from crossref_lookup import get_json

TYPE={'journal_article':'journal-article','conference_paper':'proceedings-article','book_chapter':'book-chapter'}

def title_key(s):
    if not isinstance(s,str):return ''
    s=unicodedata.normalize('NFC',s).casefold()
    return ' '.join(s.split()).rstrip('.')

def candidates(shards):
    result=set()
    for path in sorted(shards.glob('*.json')):
        for p in json.loads(path.read_text(encoding='utf-8'))['people']:
            for w in p.get('publications',[]):
                if any(normalize(w.get(k)) for k in DOI_FIELDS) or any(normalize(w.get(k),False) for k in URL_FIELDS):continue
                t=title_key(w.get('title'));year=w.get('year');typ=TYPE.get(w.get('type'))
                if not typ or not 12<=len(t)<=300 or '@' in t or '<' in t or '>' in t or not isinstance(year,(str,int)) or not re.fullmatch(r'\d{4}',str(year)):continue
                if len(t.split())<3 and not any('\u4e00'<=c<='\u9fff' for c in t):continue
                result.add((t,int(year),typ))
    return sorted(result)

def exact_match(candidate,payload):
    title,year,typ=candidate
    message=payload['message'];rows=message['items'];total=message['total-results']
    if not isinstance(rows,list) or type(total) is not int or not 0<=len(rows)<=total:raise ValueError('Malformed candidate response')
    matches=set()
    for row in rows:
        if not isinstance(row,dict):raise ValueError('Malformed result')
        titles=row.get('title')
        if not isinstance(titles,list) or not titles or title_key(titles[0])!=title or row.get('type')!=typ:continue
        dates=row.get('published',{}).get('date-parts',[])
        if not dates or not dates[0] or dates[0][0]!=year:continue
        doi=normalize(row.get('DOI'))
        if doi:matches.add(doi)
    # Multiple exact candidates may be distinct versions; never pick one by ranking.
    if len(matches)>1:return {'status':'ambiguous','dois':[]}
    if not matches:return {'status':'no_exact_match_returned','dois':[]}
    return {'status':'exact_title_year_type_candidate','dois':sorted(matches)}

def lookup(c):
    q=urlencode({'query.bibliographic':c[0],'rows':10,'select':'DOI,title,published,type'})
    try:return exact_match(c,get_json('https://api.crossref.org/works?'+q))
    except (URLError,TimeoutError,ValueError,KeyError,TypeError,AttributeError) as e:
        r={'status':'lookup_incomplete','dois':[],'error_type':type(e).__name__}
        if isinstance(e,HTTPError):r['http_status']=e.code
        return r

def run(shards,limit,start,output):
    if not 1<=limit<=20 or start<0:raise ValueError('Require 1–20 requests and nonnegative offset')
    qs=candidates(shards);existing=set(queue(shards)['dois'])
    counts=Counter();discovered=set();attempted=0;failure=None
    fingerprint=hashlib.sha256(json.dumps(qs,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    for i,c in enumerate(qs[start:start+limit]):
        if i:time.sleep(1)
        r=lookup(c);attempted+=1;counts[r['status']]+=1
        if r['status']=='lookup_incomplete':
            failure={k:r[k] for k in ('error_type','http_status') if k in r}
            break
        discovered.update(r['dois'])
    result={'source':'Crossref public title/year/type search','eligible_unique_queries':len(qs),'queue_sha256':fingerprint,'offset':start,'attempted':attempted,'next_offset':start+attempted-counts['lookup_incomplete'],'metrics':dict(counts),'failure':failure,'already_in_explicit_queue':len(discovered&existing),'new_doi_candidates':len(discovered-existing),'dois':sorted(discovered-existing),'limits':'Exact title/year/type among returned results is a candidate only, not proof of identity, uniqueness, authorship, or quality. An incomplete request is not a negative result.'}
    with output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2);f.write('\n')
    return {k:v for k,v in result.items() if k!='dois'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('shards',type=Path);p.add_argument('--limit',type=int,default=5);p.add_argument('--offset',type=int,default=0);p.add_argument('--local-output',type=Path,required=True)
    a=p.parse_args()
    if a.local_output.resolve().is_relative_to(Path(__file__).resolve().parents[1]):p.error('Output must stay outside repository')
    print(json.dumps(run(a.shards,a.limit,a.offset,a.local_output),ensure_ascii=False))
