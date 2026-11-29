"""Admin UI: no changes to sealed runs or economic inputs without explicit export."""
import json, statistics, io, csv
from pathlib import Path

def show_admin(st,root,folder):
    from economics.solution import roi_model as rm
    st.markdown('### System performance')
    if folder:
        m=json.loads((Path(folder)/'metrics.json').read_text(encoding='utf-8'))
        calls=m['model_calls']; ok=[c for c in calls if c['ok']]
        cols=st.columns(4)
        cols[0].metric('Runtime (s)',f"{m['runtime_seconds']:.2f}")
        cols[1].metric('JSON responses',f'{len(ok)}/{len(calls)}')
        cols[2].metric('Estimated kWh',f"{m.get('estimated_energy_kwh',0):.7f}")
        cols[3].metric('Tokens reported',sum(c.get('tokens',0) for c in ok))
        st.caption('65 W charger rating × measured runtime. Estimated energy, not direct electrical measurement. Fixture and live inference results are separate.')
        if ok: st.write(f"Median response latency: {statistics.median(c['seconds'] for c in ok):.2f} s; validated response failures: {sum('validation_error' in c for c in calls)}")
        rep=json.loads((Path(folder)/'report.json').read_text(encoding='utf-8'))
        from practice import fmt_local
        st.caption(f"Case: {rep.get('site_name', 'Inspection')} • Assessment: {fmt_local(rep['as_of'])} • Run: {Path(folder).name}")
        st.write('Run mode: '+('Local AI' if m['mode']=='ollama' else 'Fixture replay (no live AI)'))
        st.dataframe([{'Review type':k.replace('_',' ').capitalize(),'Share of assessments':f'{v:.0%}' if v is not None else 'Not available'} for k,v in m.get('attention_rates',{}).items()],hide_index=True,width='stretch')
        with st.expander('Model response and validation details (local logs)'):
            st.caption('Raw model replies may contain field details. Keep them local and review before sharing.')
            st.json(calls,expanded=False)
        st.download_button('Download run metrics',json.dumps(m,indent=2),'run_metrics.json','application/json')
    else: st.info('Run a case to collect performance evidence.')
    p=root/'outputs/builder_test_results.json'
    if p.exists():
        st.markdown('### Software reliability')
        t=json.loads(p.read_text(encoding='utf-8'))
        for col,(label,value) in zip(st.columns(4),[('Passed',t['tests']-t['failures']-t['errors']-t['skipped']),('Failures',t['failures']),('Errors',t['errors']),('Skipped',t['skipped'])]): col.metric(label,value)
        names={'test_attention_v5':'Attention rules','test_builder':'Engineering tools','test_corrective_v4':'Corrective recommendations','test_inspector_app':'Inspection workflow','test_november_replay':'Historical replay','test_policy':'Governance','test_presentation_final':'Interface and report'}
        st.dataframe([{'Test group':names.get(k,k),**{a.title():b for a,b in v.items()}} for k,v in t['by_suite'].items()],hide_index=True,width='stretch')
        with st.expander('Technical test evidence'): st.json(t,expanded=False)
        st.caption('Regression evidence only; fake-server checks are not independent verification or actual Ollama accuracy.')
    st.markdown('### Paired timing study')
    st.caption('Time the same administrative task manually and with AI, including routine review. Exclude physical visits. Enter observed values only; use multiple cases before changing the economic inputs.')
    with st.form('paired_timing'):
        case_label=st.text_input('Case / tester / evidence reference')
        manual=st.number_input('Manual administrative time (seconds)',0.,86400.,0.,step=1.)
        assisted=st.number_input('AI-assisted active human time (seconds, total)',0.,86400.,0.,step=1.)
        approved=st.checkbox('Both timings are observed for the same task, not estimates')
        submit=st.form_submit_button('Record timing evidence')
    if submit:
        if not approved or not case_label.strip() or manual<=0 or assisted<=0: st.error('Provide both observed timings, a reference, and confirmation.')
        else:
            from datetime import datetime,timezone
            entry={'utc':datetime.now(timezone.utc).isoformat(),'case':case_label,'manual_seconds':manual,'assisted_human_seconds':assisted,'run_folder':str(folder or ''),'provenance':'operator recorded; not independently verified'}
            dest=root/'outputs'/'paired_timings.jsonl'
            with dest.open('a',encoding='utf-8') as f:f.write(json.dumps(entry)+'\n')
            st.success('Recorded local timing evidence. No economic assumptions were silently changed.')
    dest=root/'outputs'/'paired_timings.jsonl'
    if dest.exists(): st.download_button('Download timing evidence',dest.read_bytes(),'paired_timings.jsonl','application/x-ndjson')
    st.markdown('### Cost and benefit analysis')
    st.caption('All values are scenario estimates unless supported by a named source. One query = one site assessment. Physical field inspection is unchanged.')
    src,inputs=rm.load_inputs();V=rm.values(inputs)
    with st.form('economic_scenario'):
        cols=st.columns(2)
        es=cols[0].slider('Additional escalation review (%)',0,100,round(V['escalation_rate']*100))
        tm=cols[1].number_input('Additional minutes per escalation',0.,120.,float(V['oversight_minutes_per_escalation']),step=.5)
        rt=cols[0].number_input('Routine human review minutes per assessment',0.,120.,float(V.get('routine_review_minutes',2)),step=.5)
        mt=cols[1].number_input('Manual administrative minutes per assessment',0.,120.,float(V['manual_minutes_per_query']),step=.5)
        q=cols[0].number_input('Assessments per month',1,100000,int(V['queries_per_month']))
        st.form_submit_button('Recalculate scenario')
    changes={'escalation_rate':es/100,'oversight_minutes_per_escalation':tm,'routine_review_minutes':rt,'manual_minutes_per_query':mt,'queries_per_month':q}
    res=rm.model({**V,**changes}); opt=res['verdict']; st.write('Scenario recommendation: **'+opt.upper()+'**')
    money=lambda v: f"${v:,.0f}" if v>=0 else f"−${abs(v):,.0f}"
    st.dataframe([{'Option':{'manual':'Manual','local':'Local AI','cloud':'Cloud AI'}[k],'Year 1 operating cost':money(res[k]['rows'][0]['total']),'3-year total cost':money(res[k]['setup']+sum(r['total'] for r in res[k]['rows'])),'NPV vs manual':money(res[k]['npv']),'ROI': 'Not applicable' if res[k]['roi'] is None else f"{100*res[k]['roi']:.1f}%",'Simple payback (months)':('Not applicable' if k=='manual' else 'No payback') if res[k]['payback_months'] is None else f"{res[k]['payback_months']:.1f}"} for k in rm.OPTIONS],hide_index=True,width='stretch')
    chosen=opt if opt!='manual' else 'local';st.caption('Sensitivity of '+chosen+' NPV (±25% per input; all others fixed).')
    names={'oversight_minutes_per_escalation':'Additional review time per escalation','manual_minutes_per_query':'Manual administrative time','oversight_catch_rate':'Human oversight catch rate','escalation_rate':'Escalation rate','loaded_labor_rate':'Fully loaded labor cost'}
    st.dataframe([{'Assumption':names.get(x['input'],x['input'].replace('_',' ').capitalize()),'Lower input':money(x['low']),'Higher input':money(x['high']),'NPV swing':money(x['swing']),'Baseline NPV':money(x['base'])} for x in rm.tornado({**V,**changes},chosen)[:5]],hide_index=True,width='stretch')
    modified={k:dict(v) for k,v in inputs.items()}
    for k,v in changes.items():
        if k not in modified: modified[k]={'unit':'minutes','source':'Scenario entered in V5 UI','provenance':'assumed','value':v}
        elif v!=modified[k]['value']: modified[k].update(value=v,provenance='assumed',source='Scenario entered in V5 UI; not measured')
    st.download_button('Download scenario inputs (JSON)',json.dumps(modified,indent=2),'roi_inputs_scenario.json','application/json')
    with st.expander('Input provenance and assumptions'):
        st.dataframe([{'Input':k,**v} for k,v in modified.items()],hide_index=True,width='stretch')
    for name,mime in [('roi_summary.md','text/markdown'),('roi_model.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),('roi_model.csv','text/csv')]:
        p=root/'economics/outputs'/name
        if p.exists(): st.download_button('Download packaged baseline '+name,p.read_bytes(),name,mime)
    st.caption('Packaged files are baseline inputs, not the interactive scenario. To regenerate, replace economics/roi_inputs.json with the downloaded scenario and run python economics/solution/roi_model.py --offline.')
