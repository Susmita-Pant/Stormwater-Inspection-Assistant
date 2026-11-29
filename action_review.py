"""Named human action confirmation stored separately from sealed agent results.
This is a classroom identity declaration, not authenticated production access control.
"""
import json, hashlib
from datetime import datetime, timezone
from pathlib import Path
from engine import sha

FILE='action_reviews.jsonl'

def records(folder):
    folder=Path(folder); p=folder/FILE
    if not p.exists(): return []
    rows=[json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
    prev='0'*64; report_hash=sha(folder/'report.json')
    for row in rows:
        body={k:v for k,v in row.items() if k!='hash'}
        if row['previous_hash']!=prev or hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()!=row['hash'] or row['report_hash']!=report_hash:
            raise ValueError('Corrective action review integrity check failed')
        prev=row['hash']
    return rows

def current(folder):
    return {r['item_id']:r for r in records(folder)}

def confirm(folder,item_id,inspector,text,evidence=''):
    from replay import verify_case
    from agent import Audit
    from governance import review_status
    folder=Path(folder); verify_case(folder)
    report=json.loads((folder/'report.json').read_text())
    from governance import gate
    policy=json.loads((folder/'case_inputs.json').read_text())['data']['policy']
    if gate('confirm_corrective_action',1,policy)!='HUMAN_ONLY': raise PermissionError('Corrective confirmation is human-only')
    if any(r.get('event')=='field_app_write' for r in review_status(folder)['records']):
        raise PermissionError('Draft already transferred. Hold it and create a fresh run before changing actions.')
    inspector=inspector.strip(); text=text.strip(); evidence=evidence.strip()
    if not inspector or not text or len(text)>2000 or len(evidence)>2000: raise ValueError('Named inspector and nonblank action (max 2000 characters) required')
    if not (report.get('field_observations') or {}).get('inspector') or inspector!=report['inspector_of_record']: raise PermissionError('Only the named inspector of record can confirm this action')
    proposal=next((a for a in report.get('corrective_recommendations',[]) if a['id']==item_id),None)
    base=next((a for a in report['corrective_actions'] if a['id']==item_id),None)
    if not proposal or not base or base['status']=='ESCALATE' or proposal['status']!='PROPOSED':
        raise PermissionError('Escalated or unsupported items require human assessment; revise field data and rerun, not confirmation')
    old=records(folder); audit=Audit(folder/FILE,report['decision']['policy_version'])
    if old: audit.previous=old[-1]['hash']
    audit.write(dict(event='confirm_action',item_id=item_id,inspector=inspector,confirmed_action=text,
                     edited=text!=proposal['suggestion']['text'],evidence_note=evidence,report_hash=sha(folder/'report.json'),
                     utc=datetime.now(timezone.utc).isoformat(),scope='Action plan only; not repair completion or inspection certification'))
    return current(folder)[item_id]
