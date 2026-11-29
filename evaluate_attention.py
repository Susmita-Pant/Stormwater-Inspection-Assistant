"""Replay 18 legacy September/seeded presets for regression; not field accuracy or November monitoring."""
import csv,json,tempfile
from pathlib import Path
from unittest.mock import patch
import practice,locations,agent,field_app_adapter,stations,replay
ROOT=Path(__file__).resolve().parent
P=json.loads((ROOT/'data/policy.json').read_text())
def main():
    records=[]
    with tempfile.TemporaryDirectory() as temp:
        t=Path(temp)
        with patch.object(practice,'CASES',t/'cases'),patch.object(field_app_adapter,'EXPORT',t/'export'),patch.object(stations,'LIVE_CACHE',t/'live'):
            for l in locations.LOCATIONS:
                for preset in practice.PRESETS:
                    c=practice.apply_preset(practice.new_case(l['key'],locations.resolve_worksite(l['key'],locations.worksite_options(l['key'])[0][0])),preset,P)
                    opts=[o for o in practice.candidates(c,P)[0] if o['qualifies']]
                    if opts:
                        c['station']['selected']=opts[0]['id']
                        c['station']['confirmations'][opts[0]['id']]={'by':'Synthetic demonstration assumption','utc':'2026-09-28T00:00:00+00:00'}
                    r,f=agent.run_case(c,out_root=t/'runs');a=r['attention']
                    records.append({'location':l['key'],'preset':preset,'rain_source':r['case']['rain_source']['kind'],'attention':a['level'],'engineering_review':a['engineering_review'],'technical_review':a['technical_review'],'routine_action':a['routine_action'],'rain_events':len(r['rain_evidence']['events']),'missing_hours':sum(x.startswith('Missing hourly') for x in r['escalations']),'audit':replay.verify_case(f)['audit_chain'],'mode':'fixture'})
    with (ROOT/'outputs/attention_scenarios.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
    for p in practice.PRESETS:
        rows=[r for r in records if r['preset']==p];print(p,len(rows),'engineering review',sum(r['engineering_review'] for r in rows),'of',len(rows))
    print('Fixture exercise with synthetic approvals; no claim of operational escalation rate or real-model performance.')
if __name__=='__main__':main()
