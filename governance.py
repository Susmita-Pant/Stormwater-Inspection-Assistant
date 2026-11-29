"""Decision tiers only authorize preparation and local review records.

Lab 10: human review with a hash-chained receipt.  Lab 12: rules live in data/policy.json,
the agent refuses to start on an invalid policy, and the INVARIANTS below live in code so a
text edit to the policy cannot loosen them.
"""
import json, re
from pathlib import Path
HARD_DENY={'complete_inspection','sign','submit','edit_threshold','dismiss_alert','write_source'}
# INVARIANTS (code, not policy): a policy file can be edited by anyone with a text editor;
# a code change needs a reviewer and a test run.
HUMAN_ONLY_ACTIONS={'review_discharge','export_draft_to_field_app'}
REQUIRED_SUMMARY_BANS=[r'\bcomplet',r'\bcertif',r'\bapprov']

def validate(policy):
    tiers=policy['action_tiers']
    if not policy['version'] or set(tiers)&HARD_DENY or any(type(v)!=int or v not in range(4) for v in tiers.values()):raise ValueError('Invalid policy tiers')
    if not HARD_DENY.issubset(policy['prohibited']) or not 0<=policy['confidence_threshold']<=1:raise ValueError('Invalid policy limits')
    if set(policy['agent_tools'])!={'check_rain','list_due','retrieve_swppp','compute_actions','draft_report'}:raise ValueError('Invalid tool registry')
    if set(policy['agent_tools'])&HUMAN_ONLY_ACTIONS:raise ValueError('INVARIANT: a human-only action cannot be an agent tool')
    for action in HUMAN_ONLY_ACTIONS:
        if tiers.get(action)!=3:raise ValueError('INVARIANT: '+action+' must be tier 3 (human only)')
    if 'confirm_corrective_action' in tiers and tiers['confirm_corrective_action']!=3:
        raise ValueError('INVARIANT: corrective action confirmation must be human-only')
    if 'confirm_corrective_action' in policy['agent_tools']:
        raise ValueError('INVARIANT: corrective confirmation is not an agent tool')
    if 'station_screen' in policy or 'summary_rules' in policy:
        sc=policy['station_screen'];sr=policy['summary_rules']
        if not sc.get('require_person_to_confirm'):raise ValueError('INVARIANT: a person must confirm station representativeness')
        if type(policy['max_station_km']) not in (int,float) or policy['max_station_km']<=0:raise ValueError('Invalid station distance screen')
        for p in sr['forbidden_patterns']+sr['field_claim_patterns']:re.compile(p)
        if any(b not in sr['forbidden_patterns'] for b in REQUIRED_SUMMARY_BANS):raise ValueError('INVARIANT: summary rules must forbid completion, certification and approval claims')

def gate(action,score,p):
    if action in HARD_DENY or action in p['prohibited'] or action not in p['action_tiers']:return 'REFUSED'
    tier=p['action_tiers'][action]
    if tier==3:return 'HUMAN_ONLY'
    if tier==2 and score<p['confidence_threshold']:return 'PENDING_APPROVAL'
    return 'LOCAL_DRAFT_ALLOWED'

def decision(report,policy):
    evidence=report['rain_evidence']
    checks=[not evidence['issues'],bool(report['checklist']),not report['escalations']]
    score=sum(checks)/len(checks)
    action='review_discharge' if any(d['status']=='ESCALATE' for d in report['corrective_actions']) else 'prepare_visit'
    return dict(action=action,score=score,checks=checks,gate=gate(action,score,policy),required_review=bool(report['escalations']),policy_version=policy['version'])

def human_review(folder,site):
    from replay import verify
    verify(folder)
    r=next(r for r in json.loads((folder/'reports.json').read_text()) if r['site_id']==site)
    print(json.dumps(r['decision'],indent=2))
    name=input('Reviewer name: ').strip();choice=input('Approve draft for preparation or hold? [approve/hold] ').strip()
    if not name or choice not in ('approve','hold'):raise ValueError('Name and decision required')
    from engine import sha
    from datetime import datetime,timezone
    rec=dict(run=r['run_id'],site=site,decision=choice,reviewer=name,utc=datetime.now(timezone.utc).isoformat(),audit_hash=sha(folder/'audit.jsonl'),scope='draft review only',policy=r['decision']['policy_version'])
    from agent import Audit
    target=folder/('review_'+site+'.jsonl')
    with target.open('x'):pass
    Audit(target,rec['policy']).write(rec)

# ---------------------------------------------------------------- practice cases (app)
REVIEW_FILE='review.jsonl'

def review_status(folder):
    """Latest human decision on a practice run, read from its own hash-chained file."""
    p=Path(folder)/REVIEW_FILE
    if not p.exists():return {'status':'AWAITING_HUMAN_REVIEW','label':'Awaiting human review','records':[]}
    recs=[json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
    last=[r for r in recs if r.get('event')=='review']
    if not last:return {'status':'AWAITING_HUMAN_REVIEW','label':'Awaiting human review','records':recs}
    r=last[-1]
    label=('Draft approved for transfer to the field app by '+r['reviewer'] if r['decision']=='approve'
           else 'Draft held by '+r['reviewer'])
    return {'status':'APPROVED_DRAFT' if r['decision']=='approve' else 'HELD','label':label,'reviewer':r['reviewer'],
            'utc':r['utc'],'note':r.get('note',''),'records':recs}

def review_case(folder,reviewer,choice,note='',policy=None):
    """The ONLY path to the field-app outbox. Called from the app by a person, never by the agent."""
    from replay import verify_case
    from engine import sha
    from datetime import datetime,timezone
    from agent import Audit
    folder=Path(folder);reviewer=(reviewer or '').strip()
    if not reviewer:raise ValueError('Type the reviewer name. A review without a name is not recorded.')
    if choice not in ('approve','hold'):raise ValueError('Choose approve or hold.')
    verify_case(folder)                       # refuse to review a tampered run
    report=json.loads((folder/'report.json').read_text(encoding='utf-8'))
    policy=policy or json.loads((Path(__file__).resolve().parent/'data/policy.json').read_text())
    if gate('export_draft_to_field_app',1,policy)!='HUMAN_ONLY':raise PermissionError('Policy does not mark export as human-only')
    import action_review
    confirmations=action_review.current(folder)
    if choice=='approve' and any(x['status']=='PROPOSED' and x['id'] not in confirmations for x in report.get('corrective_recommendations', [])):
        raise PermissionError('Confirm proposed corrective actions before transferring the draft')
    p=folder/REVIEW_FILE
    a=Audit(p,policy['version'])
    if p.exists():
        lines=[json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
        if lines:a.previous=lines[-1]['hash']
    rec=dict(event='review',run=report['run_id'],site=report['site_id'],decision=choice,reviewer=reviewer,note=note,
             utc=datetime.now(timezone.utc).isoformat(),audit_hash=sha(folder/'audit.jsonl'),
             scope='Draft disposition only. The inspector of record still inspects, records and certifies in the field app.')
    a.write(rec)
    if choice=='approve':
        import field_app_adapter
        path=field_app_adapter.write_outbox(folder,report,rec)
        a.write(dict(event='field_app_write',run=report['run_id'],file=str(path.name),sha256=sha(path),
                     status_written='DRAFT_PENDING_INSPECTOR',utc=datetime.now(timezone.utc).isoformat(),authorized_by=reviewer))
    return review_status(folder)

if __name__ == '__main__':
    import sys
    human_review(Path(sys.argv[1]),sys.argv[2])
