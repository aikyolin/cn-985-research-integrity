"""Match DOI-only local candidates against a local Crossref Retraction Watch CSV.

No author/affiliation metadata is retained or emitted. Matches are discovery
candidates, never findings. Missing DOI or no match is not evidence of no notice.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

from doi_queue import normalize, queue

REQUIRED = {'Record ID', 'OriginalPaperDOI', 'RetractionDOI', 'RetractionNature',
            'RetractionDate'}


def match(csv_path, dois):
    target = {d for x in dois if (d := normalize(x))}
    matched = {}
    stats = Counter(csv_rows=0, original_doi_missing_or_invalid=0, matching_rows=0,
                    matching_rows_without_notice_doi=0, duplicate_exact_matches=0)
    with csv_path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if not REQUIRED.issubset(reader.fieldnames or []) or len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError('Unexpected CSV schema')
        for row in reader:
            if None in row or any(row.get(k) is None for k in REQUIRED):
                raise ValueError('Malformed CSV row')
            stats['csv_rows'] += 1
            original = normalize(row['OriginalPaperDOI'])
            if original is None:
                stats['original_doi_missing_or_invalid'] += 1
                continue
            if original not in target:
                continue
            stats['matching_rows'] += 1
            notice = normalize(row['RetractionDOI'])
            if not notice:
                stats['matching_rows_without_notice_doi'] += 1
            rec = {'original_doi': original, 'notice_doi': notice,
                   'record_id': row['Record ID'].strip(),
                   'notice_type_as_listed': row['RetractionNature'].strip(),
                   'notice_date_as_listed': row['RetractionDate'].strip(),
                   'status': 'publisher_confirmation_required'}
            key = tuple(rec.values())
            if key in matched:
                stats['duplicate_exact_matches'] += 1
            matched[key] = rec
    if not stats['csv_rows']:
        raise ValueError('Empty CSV')
    hits = {r['original_doi'] for r in matched.values()}
    stats.update(candidate_dois=len(target), matched_unique_dois=len(hits),
                 unmatched_candidate_dois=len(target-hits),
                 unique_matching_rows=len(matched))
    return {'status': 'metadata_discovery_no_misconduct_inference',
            'metrics': dict(stats), 'matches': list(matched.values()),
            'limits': 'No match does not prove absence of updates; source coverage limited; verify original publisher notice.'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('shards',type=Path)
    p.add_argument('csv',type=Path)
    p.add_argument('--local-output',type=Path,required=True)
    a=p.parse_args()
    repo=Path(__file__).resolve().parents[1]
    if a.local_output.resolve().is_relative_to(repo):
        p.error('Output must be outside repository')
    q=queue(a.shards)
    result=match(a.csv,q['dois'])
    with a.csv.open('rb') as f:
        result['csv_sha256']=hashlib.file_digest(f,'sha256').hexdigest()
    a.local_output.parent.mkdir(parents=True,exist_ok=True)
    with a.local_output.open('x',encoding='utf-8') as f:
        json.dump(result,f,ensure_ascii=False,indent=2)
        f.write('\n')
    print(json.dumps({'status':result['status'],'metrics':result['metrics'],
                      'csv_sha256':result['csv_sha256'],'limits':result['limits']},ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()
