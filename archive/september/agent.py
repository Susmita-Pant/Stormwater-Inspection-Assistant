"""Bounded multi-tool agent: local Ollama or explicit deterministic fixture replay.

Two entry points share one per-site pipeline:
  run()       six-site batch replay from data/ (unchanged behavior)
  run_case()  one practice case from the inspector app, sealed in its own run folder

The model selects one initial tool and, when a suitable field deficiency exists, chooses an applicable cited repair. Python retrieves the mandatory checklist and assembles the validated summary. The model never computes rainfall, deadlines or station eligibility and has no tool
that completes, signs, submits or writes to the field app.
"""
from governance import validate, decision
import argparse, csv, hashlib, html, json, time, uuid
from pathlib import Path
from engine import load, dt, sha, stamp, rain_check, due_list, retrieve, corrective, validate_draft, authorize, dispatch, validate_inputs
import ollama_client
import attention
ROOT=Path(__file__).resolve().parent
SYSTEM=(ROOT/'prompts/system.txt')

MODEL_CALLS=ollama_client.CallLog()
def ask(payload,cfg,purpose='call',system_file=SYSTEM):
    return ollama_client.chat_json(system_file.read_text(),payload,cfg,MODEL_CALLS,purpose)

class Audit:
    def __init__(self,path,version):self.version=version;self.path=path;self.previous='0'*64
    def write(self,event):
        record={'policy_version':self.version,'previous_hash':self.previous,**event}
        self.previous=hashlib.sha256(json.dumps(record,sort_keys=True).encode()).hexdigest()
        record['hash']=self.previous
        with self.path.open('a',encoding='utf-8') as f:f.write(json.dumps(record)+'\n')

def _site_pipeline(site,data,now,begin,mode,cfg,audit,runid,as_of):
    state={};issues=[];trace=[]
    def draft():
        hits=state['retrieve_swppp']['hits']
        # All mandatory controls are known; copying them with an LLM adds no value.
        reply={'items':[{'section_id':h['id'],'quote':h['text'],'action':h['action']} for h in hits]}
        return validate_draft(reply,hits)
    tools={
      'check_rain':lambda:rain_check(site,data['rain'],now,begin,data['policy']),
      'list_due':lambda:due_list(site,state['check_rain'],data['inspections'],now),
      'retrieve_swppp':lambda:retrieve(site,data['swppp']),
      'compute_actions':lambda:[corrective(d,site) for d in data['deficiencies'] if d['site_id']==site['id'] and dt(d['discovered_at'])<=now],
      'draft_report':draft}
    context={'policy':data['policy'],'tools':tools}
    # Every stage is mandatory. The model chooses between available independent tools, but cannot skip gates.
    for step in range(5):
        pending=[t for t in tools if t not in state]
        allowed=[t for t in pending if (t!='list_due' or 'check_rain' in state) and (t!='draft_report' or 'retrieve_swppp' in state)]
        tool=allowed[0];reason='Required workflow stage: '+tool
        if mode=='ollama' and step==0:
            try:
                choice=ask({'task':'route','allowed_tools':allowed,'schema':{'tool':'one allowed tool','reason':'brief reason'},'site_id':site['id']},cfg,'route')
                if not isinstance(choice,dict) or set(choice)!={'tool','reason'} or not isinstance(choice['reason'],str):raise ValueError('Invalid routing contract')
                tool=choice['tool'];reason='Model selected '+str(tool)+' from available tools; all remaining stages mandatory'
                authorize(tool,data['policy'])
                if tool not in allowed:raise ValueError('Dependency or repeated tool violation')
            except Exception as e:
                issues.append('Model route rejected: '+str(e));MODEL_CALLS[-1]['validation_error']=str(e);tool=allowed[0];reason='Deterministic recovery after model failure'
        t0=time.perf_counter()
        try:result=dispatch(tool,{},context)
        except Exception as e:
            issues.append(tool+': '+str(e));result=[] if tool=='draft_report' else {'status':'ESCALATE','error':str(e)}
        failed=isinstance(result,dict) and 'error' in result or (tool=='draft_report' and not result);state[tool]=result;trace.append(tool)
        audit.write({'event':'tool','site_id':site['id'],'tool':tool,'reason':reason,'args':{},'failed':failed,'result':result,'latency_seconds':time.perf_counter()-t0})
    rain=state['check_rain'];retrieved=state['retrieve_swppp'];actions=state['compute_actions']
    issues+=rain.get('issues',[])
    if retrieved.get('missing_or_conflicting_controls'):issues.append('SWPPP missing/conflicting control sections')
    if any(a['status']=='ESCALATE' for a in actions):issues.append('Deficiency needs inspector assessment')
    return {'schema_version':'1.0','run_id':runid,'site_id':site['id'],'site_name':site['name'],
      'status':'ESCALATE' if issues else 'DRAFT','inspection_status':'NOT_COMPLETED','inspector_of_record':site['inspector'],
      'mode':mode,'as_of':as_of,'rain_evidence':rain,'due_list':state['list_due'],
      'checklist':state['draft_report'],'corrective_actions':actions,'escalations':issues,
      'field_observations':None,'inspection_started_at':None,'inspection_finished_at':None,'signature':None,
      'limitations':['Preparation draft only. Inspector must enter observations and certify in the external form.',
      'Baseline Part 4.2 only; snowmelt, dewatering and special/reduced schedules need domain review.',
      'Consecutive wet dates with a qualifying or uncertain storm require review; hourly crossings use conservative earliest-hour deadlines.'], 'tool_trace':trace}

def _code_hashes(root):
    h={str(p.relative_to(root)):sha(p) for p in sorted((root/'prompts').glob('*')) if p.is_file()}
    h.update({p.name:sha(p) for p in sorted(root.glob('*.py'))});return h

def run(root=ROOT,mode='fixture',as_of='2026-10-02T00:00:00+00:00',start='2026-09-26T00:00:00+00:00',model=None,out=None):
    MODEL_CALLS.clear();root=Path(root); data=load(root);validate_inputs(data);validate(data['policy']);now=dt(as_of);begin=dt(start)
    cfg=ollama_client.load_config()
    if model:cfg['model']=model
    if now<begin:raise ValueError('as_of precedes start')
    runid=uuid.uuid4().hex;out=Path(out or root/'outputs'/runid);out.mkdir(parents=True,exist_ok=False)
    inputs={str(p.relative_to(root)):sha(p) for folder in ['data','prompts','sources'] for p in sorted((root/folder).glob('*')) if p.is_file()}
    inputs.update({p.name:sha(p) for p in sorted(root.glob('*.py'))})
    audit=Audit(out/'audit.jsonl',data['policy']['version']);audit.write({'event':'start','run_id':runid,'mode':mode,'model':cfg['model'] if mode=='ollama' else None,'as_of':as_of,'start':start,'input_hashes':inputs})
    reports=[];started=time.perf_counter()
    for site in data['sites']:
        report=_site_pipeline(site,data,now,begin,mode,cfg,audit,runid,as_of)
        report['attention']=attention.classify(report);report['decision']=decision(report,data['policy']);audit.write({'event':'gate','site_id':site['id'],'decision':report['decision']});reports.append(report)
    (out/'reports.json').write_text(json.dumps(reports,indent=2))
    with (out/'due_list.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['site_id','kind','due_utc','state','review_status'])
        for r in reports:
            for due in r['due_list']:w.writerow([r['site_id'],due['kind'],due['due_utc'],due['state'],r['status']])
    sections=[]
    for r in reports:
        ev=r['rain_evidence']
        lines=['<h2>'+html.escape(r['site_id']+' - '+r['site_name'])+'</h2>', '<p><strong>'+r['status']+' | NOT COMPLETED</strong></p>']
        lines.append('<p>Inspector: '+html.escape(r['inspector_of_record'])+' | Weather station: '+html.escape(ev['station_id']+' '+(ev.get('station_name') or ''))+' | Site to station distance (km): '+str(ev['distance_km'])+'</p>')
        lines.append('<table><tr><th>Inspection</th><th>Due UTC</th><th>State</th></tr>')
        for d in r['due_list']:lines.append('<tr>'+''.join('<td>'+html.escape(str(d[k]))+'</td>' for k in ['kind','due_utc','state'])+'</tr>')
        lines.append('</table><h3>Checklist for inspector review</h3><ul>')
        for c in r['checklist']:lines.append('<li>'+html.escape(c['task'])+'<br><small>'+html.escape(c['citation']+' | '+c['version'])+'</small></li>')
        lines.append('</ul><h3>Corrective actions</h3>')
        for a in r['corrective_actions']:
            lines.append('<p><strong>'+html.escape(a['id']+' | '+a['status'])+'</strong><br>'+html.escape(a['note'])+'</p>')
            lines.append('<p>Completion due (UTC): '+html.escape(str(a['completion_due'] or 'Human review required'))+'<br>Initial record due (UTC): '+html.escape(str(a['record_due'] or 'See inspector requirements'))+'<br>Basis: '+html.escape(str(a['citation'] or a.get('reason','Needs review')))+'</p>')
        lines.append('<h3>Needs review</h3><ul>'+''.join('<li>'+html.escape(x)+'</li>' for x in r['escalations'])+'</ul>')
        sections.append(''.join(lines))
    label='Fixture replay (no model call)' if mode=='fixture' else 'Ollama '+cfg['model']
    (out/'report.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><title>Stormwater inspection preparation</title><style>body{font:17px Arial;max-width:1000px;margin:40px auto;padding:20px;color:#18322e}table{border-collapse:collapse;width:100%}td,th{padding:12px;border:1px solid #ccc;text-align:left}h2{margin-top:48px}small{color:#555}p{overflow-wrap:anywhere}</style><h1>Stormwater inspection preparation</h1><p>Educational replay: synthetic inspection/site records and cached public rain | Drafted by: '+html.escape(label)+' | DRAFT - NOT AN INSPECTION RECORD</p>'+''.join(sections)+'</html>')
    metrics={'successful_model_calls':MODEL_CALLS.successes(),'model_calls':list(MODEL_CALLS),'mode':mode,'runtime_seconds':time.perf_counter()-started,'site_count':len(reports),'energy_kwh':None,'operator_minutes_saved':None,'live_model_validated':False}
    metrics.update(energy_metrics(metrics['runtime_seconds'], reports, mode))
    (out/'metrics.json').write_text(json.dumps(metrics,indent=2))
    hashes={p.name:sha(p) for p in out.iterdir() if p.name!='audit.jsonl'}
    audit.write({'event':'finish','output_hashes':hashes,'metrics':metrics})
    print('Output folder:',out);return reports,out

# ---------------------------------------------------------------- one practice case
def energy_metrics(seconds,reports,mode):
    return {'estimated_energy_kwh':seconds*65/3600000,'rated_power_w':65,'energy_provenance':'rated charger power x measured runtime; not metered','estimated_electricity_usd':seconds*65/3600000*.13,'electricity_price_assumed_usd_per_kwh':.13,'attention_rates':attention.metrics(reports),'inference_mode':mode}

def run_case(case,mode='fixture',out_root=None,policy=None,cfg=None):
    """Run the five tools for one practice case, draft a validated summary, seal everything."""
    import practice, summary, field_app_adapter, corrective_assist
    MODEL_CALLS.clear();started=time.perf_counter()
    policy=policy or json.loads((ROOT/'data/policy.json').read_text());validate(policy)
    cfg=cfg or ollama_client.load_config()
    if not case.get('case_id'):case=practice.save_case(case)
    data,meta=practice.engine_inputs(case,policy)
    export_path=field_app_adapter.write_export(case)                  # what the field app would export
    inspections,deficiencies=field_app_adapter.read_export(export_path)  # what the agent reads back
    data['inspections']=inspections;data['deficiencies']=deficiencies
    validate_inputs(data)
    health=ollama_client.health(cfg) if mode=='ollama' else None
    effective=mode;fallback=None
    if mode=='ollama' and not (health['reachable'] and health['model_present']):
        effective='fixture';fallback=health['error']
    runid=uuid.uuid4().hex
    out=Path(out_root or ROOT/'outputs'/'practice')/case['case_id']/runid;out.mkdir(parents=True,exist_ok=False)
    w=case['window'];now=dt(w['as_of_utc']);begin=dt(meta.get('evaluation_start_utc',w['start_utc']))
    sealed={'data':data,'case':case,'meta':meta,'as_of':w['as_of_utc'],'start':stamp(begin),
            'field_app_export':{'file':(export_path.relative_to(ROOT).as_posix() if export_path.is_relative_to(ROOT) else str(export_path)),'sha256':sha(export_path)}}
    (out/'case_inputs.json').write_text(json.dumps(sealed,indent=2,default=str))
    inputs=_code_hashes(ROOT);inputs['case_inputs.json']=sha(out/'case_inputs.json')
    audit=Audit(out/'audit.jsonl',policy['version'])
    audit.write({'event':'start','run_id':runid,'case_id':case['case_id'],'mode_requested':mode,'mode':effective,
                 'model':cfg['model'] if effective=='ollama' else None,'ollama_health':health,'fallback_reason':fallback,
                 'as_of':w['as_of_utc'],'start':stamp(begin),'input_hashes':inputs,
                 'sources':{'site':case['site']['label'],'rainfall':meta['rain_source'].get('label'),
                            'field':practice.FIELD_SOURCES[case['field']['source']]}})
    site=data['sites'][0]
    report=_site_pipeline(site,data,now,begin,effective,cfg,audit,runid,w['as_of_utc'])
    report['checklist_producer']='Python: exact retrieved SWPPP text, validated'
    if fallback: report['escalations'].append('Model unavailable: '+fallback);report['status']='ESCALATE'
    report['field_mapping_notes']=meta['field_notes']
    report['escalations']+=meta['field_notes']
    if meta['field_notes']:report['status']='ESCALATE'
    blank=practice.field_is_blank(case['field'])
    f=case['field']
    report['field_observations']=None if blank else {
        'source':practice.FIELD_SOURCES[f['source']],'inspector':f.get('inspector_of_record') or None,
        'inspection_start_local':f.get('inspection_start_local'),'inspection_end_local':f.get('inspection_end_local'),
        'note':f.get('observation_note') or None,'controls':f['controls'],'possible_discharge':f['possible_discharge'],
        'deficiency_kind':f['deficiency_kind'],'classification_confirmed':f['classification_confirmed']}
    report['inspection_started_at']=practice.to_utc(f.get('inspection_start_local'))
    report['inspection_finished_at']=practice.to_utc(f.get('inspection_end_local'))
    report['case']={'case_id':case['case_id'],'location_key':case['location_key'],'site':case['site'],
                    'preset':case.get('preset'),'window':w,'rain_source':meta['rain_source'],'network':meta['network'],
                    'candidates':meta['candidates'],'selected_station':meta['selected_station'],
                    'field_source':practice.FIELD_SOURCES[f['source']],'history':f['history'],'schedule':f['schedule'],
                    'field_app_export':sealed['field_app_export']}
    retrieved=retrieve(site,data['swppp'])
    report['corrective_recommendations'], action_issues=corrective_assist.build(report,case,retrieved['hits'],
        (lambda payload: ask(payload,cfg,'corrective_action',ROOT/'prompts/corrective_system.txt')) if effective=='ollama' else None)
    if action_issues and MODEL_CALLS and MODEL_CALLS[-1].get('purpose')=='corrective_action' and any('selection rejected' in x for x in action_issues):
        MODEL_CALLS[-1]['validation_error']='; '.join(action_issues)
    report['escalations']+=action_issues
    if action_issues: report['status']='ESCALATE'
    audit.write({'event':'corrective_recommendations','site_id':site['id'],'recommendations':report['corrective_recommendations'],'issues':action_issues})
    expl=summary.explain(report,case,data['rain'],policy);report['explanation']=expl
    F=summary.facts(report,case,expl)
    producer='python';rejected=None;sentences=summary.template(F)
    summary.validate({'sentences':sentences},F,blank,policy['summary_rules'])   # the fallback must pass the same rules
    calls=list(MODEL_CALLS);ok=[c for c in calls if c['ok']]
    if effective=='fixture':
        label='Fixture replay' + (f' (Ollama requested but unavailable: {fallback})' if fallback else ' (no model call)')
    else:
        label=f"Ollama {cfg['model']}: {len(ok)} of {len(calls)} JSON calls returned; checklist and summary rendered by Python"
    report['summary']={'producer':producer,'label':label,'sentences':sentences,'facts':F,'rejected_reason':rejected}
    report['model_use']={'requested':mode,'effective':effective,'model':cfg['model'],'fallback_reason':fallback,
                         'health':health,'calls':calls,'successful_calls':len(ok),'used_model':bool(ok),'validated_calls':sum(c['ok'] and not c.get('validation_error') for c in calls),'label':label}
    audit.write({'event':'summary','site_id':site['id'],'producer':producer,'rejected_reason':rejected,'sentences':sentences})
    report['attention']=attention.classify(report);report['decision']=decision(report,policy);audit.write({'event':'gate','site_id':site['id'],'decision':report['decision']})
    (out/'report.json').write_text(json.dumps(report,indent=2,default=str))
    metrics={'successful_model_calls':ok,'model_calls':calls,'mode':effective,'mode_requested':mode,
             'runtime_seconds':time.perf_counter()-started,'site_count':1,
             'tool_latency_note':'see audit.jsonl latency_seconds','energy_kwh':None}
    metrics.update(energy_metrics(metrics['runtime_seconds'],[report],effective))
    metrics['validated_model_calls']=sum(c['ok'] and not c.get('validation_error') for c in calls)
    (out/'metrics.json').write_text(json.dumps(metrics,indent=2))
    hashes={p.name:sha(p) for p in out.iterdir() if p.is_file() and p.name not in ('audit.jsonl',)}
    audit.write({'event':'finish','output_hashes':hashes,'metrics':metrics})
    return report,out

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=['fixture','ollama'],default='fixture');p.add_argument('--as-of',default='2026-10-02T00:00:00+00:00');p.add_argument('--start',default='2026-09-26T00:00:00+00:00');p.add_argument('--model',help='Override the model in ollama_config.txt');p.add_argument('--out');a=p.parse_args()
    run(mode=a.mode,as_of=a.as_of,start=a.start,model=a.model,out=a.out)
