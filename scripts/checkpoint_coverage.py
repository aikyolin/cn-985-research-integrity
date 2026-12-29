"""Read-only private DOI checkpoint/queue reconciliation. No network or finding inference."""
import argparse
import hashlib
import json
from pathlib import Path
import doi_queue

def digest(dois):
    return hashlib.sha256(('\n'.join(sorted(dois))+'\n').encode()).hexdigest()

def summarize(queue,state):
    if state.get('version')!=1 or not isinstance(state.get('records'),dict):
        raise ValueError('unsupported checkpoint')
    requested=set(queue['dois']);records=state['records']
    for d,v in records.items():
        if doi_queue.normalize(d)!=d or not isinstance(v,dict):
            raise ValueError('invalid record key or shape')
        result=v.get('latest_result')
        if not isinstance(result,dict) or result.get('doi')!=d:
            raise ValueError('record DOI mismatch')
    matched=requested & records.keys()
    complete={d for d in matched if records[d].get('status')=='metadata_complete'
              and records[d]['latest_result'].get('metadata',{}).get('status')=='retrieved'
              and records[d]['latest_result'].get('reverse',{}).get('status')=='complete_page'
              and records[d]['latest_result'].get('reverse',{}).get('unmatched')==0}
    return {'status':'private_checkpoint_coverage_only','queue_sha256':digest(requested),
            'queue_dois':len(requested),'matched_checkpoint_records':len(matched),
            'metadata_complete_records':len(complete),'incomplete_or_unproved_records':len(matched-complete),
            'no_checkpoint_record':len(requested-matched),'checkpoint_only_records':len(records.keys()-requested),
            'provider_retry_after':state.get('provider_retry_after'),
            'limits':'No checkpoint record means no recovered evidence, not necessarily never queried. Metadata completion is not paper review or misconduct assessment.'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('shards',type=Path);p.add_argument('--state',type=Path,required=True)
    a=p.parse_args()
    if not a.state.is_file():p.error('No recovered checkpoint; cannot infer unattempted DOI status')
    q=doi_queue.queue(a.shards);s=json.loads(a.state.read_text(encoding='utf-8'))
    print(json.dumps(summarize(q,s),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
