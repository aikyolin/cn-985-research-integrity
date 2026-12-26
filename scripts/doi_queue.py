"""Derive a local, DOI-only screening queue from an academic bibliography snapshot.

Not an author identity verification, finding, ranking, or publication list.
No network access: only designated DOI fields and exact DOI resolver URLs are read.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

DOI = re.compile(r'10\.\d{4,9}/[^\s<>"\x00-\x1f]+\Z', re.I)
DOI_FIELDS = ('doi', 'doi_as_source', 'doi_as_listed')
URL_FIELDS = ('doi_url', 'url', 'publisher_url', 'native_doi_url')


def normalize(value, allow_bare=True):
    if not isinstance(value, str):
        return None
    value = value.strip()
    if value.lower().startswith(('http://', 'https://')):
        try:
            url = urlsplit(value)
        except ValueError:
            return None
        if url.netloc.lower() not in ('doi.org', 'dx.doi.org') or url.query or url.fragment:
            return None
        value = unquote(url.path.removeprefix('/'))
    elif not allow_bare:
        return None
    if len(value) > 512 or not DOI.fullmatch(value):
        return None
    return value.lower()


def queue(root, excluded=()):
    counts = Counter(bibliography_entries=0, no_explicit_doi=0, conflicting_doi_fields=0, single_doi_entries=0)
    found = set()
    files = sorted(root.glob('*.json'))
    if not files:
        raise ValueError('No bibliography shards')
    for path in files:
        data = json.loads(path.read_text(encoding='utf-8'))
        for person in data['people']:
            for work in person.get('publications', []):
                counts['bibliography_entries'] += 1
                ids = {key for field in DOI_FIELDS if (key := normalize(work.get(field)))}
                ids.update(key for field in URL_FIELDS if (key := normalize(work.get(field), False)))
                if not ids:
                    counts['no_explicit_doi'] += 1
                    continue
                if len(ids) > 1:
                    counts['conflicting_doi_fields'] += 1
                    continue
                counts['single_doi_entries'] += 1
                found.update(ids)
    skip = {normalize(x) for x in excluded}
    skip.discard(None)
    ready = sorted(found - skip)
    counts['unique_dois'] = len(found)
    counts['excluded_previously_screened'] = len(found & skip)
    counts['queue_size'] = len(ready)
    return {'status': 'bibliographic_candidates_only', 'metrics': dict(counts), 'dois': ready,
            'limits': 'DOIs need metadata confirmation; no authorship, paper quality, or completeness inference.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('shards', type=Path)
    parser.add_argument('--exclude-file', type=Path, help='One previously screened DOI per line')
    parser.add_argument('--limit', type=int, default=50)
    args = parser.parse_args()
    if not 1 <= args.limit <= 50:
        parser.error('limit must be 1–50')
    skipped = args.exclude_file.read_text(encoding='utf-8').splitlines() if args.exclude_file else ()
    result = queue(args.shards, skipped)
    result['dois'] = result['dois'][:args.limit]
    result['metrics']['selected_for_this_run'] = len(result['dois'])
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
