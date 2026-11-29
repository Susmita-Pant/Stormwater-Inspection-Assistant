"""Stormwater inspection desk (Streamlit). Run:  py -m streamlit run app.py

One practice case at a time. The screen answers four questions in order:
which site, where rain was measured, why it was (or was not) flagged, and what to do next.
"""
import copy, csv, json, html
from datetime import datetime, time as dtime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st
import streamlit.components.v1 as components

import attention, action_review, agent, governance, locations, ollama_client, practice, report_html, stations, summary, svgmap
from engine import dt, stamp, dispatch

ROOT = Path(__file__).resolve().parent
TZ = ZoneInfo(practice.TZ)
st.set_page_config(page_title='Stormwater inspection desk', page_icon='🌧️', layout='wide')
st.markdown("""<style>
.status-box{padding:14px 18px;border-left:10px solid #1D2B33;background:#EEF2F3;margin:6px 0 10px}
.status-box .line{font-size:1.35rem;font-weight:700;line-height:1.3}
.status-box.FLAGGED{border-color:#B35C00}.status-box.NEEDS_REVIEW{border-color:#5F3DC4}
.status-box.NOT_FLAGGED,.status-box.ON_RECORD{border-color:#2B6A3A}
.chip{display:inline-block;border:1.5px solid #1D2B33;padding:2px 9px;margin:6px 6px 0 0;font-size:.9rem;background:#fff;color:#1D2B33}
.q{font-weight:700;font-size:1.08rem;margin:2px 0 4px}.muted{color:#5B6B73;font-size:.9rem}
</style>""", unsafe_allow_html=True)


def show_svg(svg, height):
    components.html(f"<div style='max-width:900px;margin:0'>{svg}</div>", height=height, scrolling=False)


def policy():
    p = json.loads((ROOT / 'data/policy.json').read_text()); governance.validate(p); return p


@st.cache_data(ttl=20, show_spinner=False)
def ollama_health(_stamp):
    return ollama_client.health()


ss = st.session_state
ss.setdefault('loc', locations.DEFAULT_KEY); ss.setdefault('case', None); ss.setdefault('show_form', False)
ss.setdefault('run_folder', None); ss.setdefault('health_stamp', 0); ss.setdefault('flash', None)
P = policy()

# ---------------------------------------------------------------- sidebar: status and monitoring (Lab 11)
with st.sidebar:
    st.header('Navigation')
    if ss.get('next_page'):
        ss['page']=ss.pop('next_page')
    page=st.radio('Go to', ['Dashboard','Inspection','Review & reports','System admin'], key='page')
    st.divider()
    st.markdown('**Run settings**')
    h = ollama_health(ss.health_stamp)
    if h['reachable'] and h['model_present']:
        st.markdown(f"**Ollama:** ✓ reachable (version {h['version']})  \n**Model:** {h['model']} ✓ pulled")
    elif h['reachable']:
        st.markdown(f"**Ollama:** ✓ reachable  \n**Model:** {h['model']} ✗ not pulled")
        st.caption(h['error'])
    else:
        st.markdown(f"**Ollama:** ✗ not reachable  \n**Model configured:** {h['model']}")
        st.caption('Runs will be labeled Fixture replay. ' + (h['error'] or ''))
    if st.button('Recheck Ollama'):
        ss.health_stamp += 1; st.rerun()
    default_mode = 0 if (h['reachable'] and h['model_present']) else 1
    mode_label = st.radio('Draft with', ['Ollama (local model)', 'Fixture replay (no model)'], index=default_mode,
                          help='Fixture replay runs the same tools and rules but writes the summary from a template.')
    ss.mode = 'ollama' if mode_label.startswith('Ollama') else 'fixture'
    st.divider()
    m = stations.cached_snapshot_meta()
    st.markdown('**Weather data**')
    ss.prefer_live = st.toggle('Try live IEM download', value=False,
                               help='Off: use the cached historical snapshot (works offline). On: download from IEM; '
                                    'falls back to the cache if the network is down.')
    st.caption(f"Cached snapshot: {m.get('observations_utc', 'n/a')} UTC. {m.get('retrieved', '')} "
               'This is historical weather, not live weather.')
    st.markdown(f"**Policy:** version {P['version']} (data/policy.json)")
    if ss.run_folder:
        met = json.loads((Path(ss.run_folder) / 'metrics.json').read_text())
        aud = [json.loads(x) for x in (Path(ss.run_folder) / 'audit.jsonl').read_text().splitlines()]
        tools = [a for a in aud if a['event'] == 'tool']
        st.divider(); st.markdown('**Last run monitoring**')
        st.caption(f"Runtime {met['runtime_seconds']:.2f} s; {len(tools)} tool calls, "
                   f"{sum(t['failed'] for t in tools)} failed; model calls {len(met['successful_model_calls'])} ok of "
                   f"{len(met['model_calls'])}; mode used: {met['mode']}. Energy estimate at an assumed 65 W: "
                   f"{met['runtime_seconds'] * 65 / 3.6e6:.6f} kWh (estimate, not measured).")

# ---------------------------------------------------------------- header and site selection
st.title('Stormwater inspection assistant — V5')
st.caption('Educational prototype for CIVE 580C8 Option 4. It prepares drafts only: the inspector of record inspects, '
           'decides and certifies in the field app. Live demo of the software, using cached historical weather.')
if ss.flash: st.success(ss.flash); ss.flash = None

if page=='Dashboard':
    st.subheader('1. Know which sites need attention')
    st.caption('Use the archived six-site replay to see outstanding obligations. Select Inspection to create a new case.')
    with st.expander('Six-site rainy-week replay — inspection due list', expanded=True):
        st.caption('Historical batch replay: September 26 to October 1, 2026 (MDT). Synthetic site and inspection records; cached public rainfall. Independent of the individual case below.')
        due_file = ROOT / 'outputs' / 'six_demo' / 'due_list.csv'
        if due_file.exists():
            with due_file.open(newline='', encoding='utf-8') as f:
                due_rows = list(csv.DictReader(f))
            labels = {x['site_id']: x['label'] for x in locations.LOCATIONS}
            st.dataframe([{'Site': labels.get(r['site_id'], r['site_id']), 'Type': r['kind'],
                           'Deadline (MDT)': practice.fmt_local(r['due_utc']), 'State': r['state'],
                           'Review': r['review_status']} for r in due_rows], hide_index=True, width='stretch')
            batch_file=due_file.parent/'reports.json'
            if batch_file.exists():
                batch=json.loads(batch_file.read_text())
                st.markdown('**Six-site attention queue (historical replay)**')
                att=[(r,attention.classify(r)) for r in batch]
                cols=st.columns(4)
                for col,(label,value) in zip(cols,[('Sites',len(batch)),('Open storm obligations',sum(x['kind']=='storm' and x['state'] in ('DUE','OVERDUE') for x in due_rows)),('Overdue obligations',sum(x['state']=='OVERDUE' for x in due_rows)),('Sites needing engineering review',sum(a['engineering_review'] for _,a in att))]): col.metric(label,value)
                st.dataframe([{'Site':labels.get(r['site_id'],r['site_id']),'Attention':a['level'],'Reason':i['reason']} for r,a in att for i in a['items'] if not i['reason'].startswith('Missing hourly')],hide_index=True,width='stretch')
                with st.expander('Missing rainfall intervals by site'):
                    for r,a in att:
                        gaps=sum(i['reason'].startswith('Missing hourly') for i in a['items'])
                        if gaps: st.write(f"{labels.get(r['site_id'],r['site_id'])}: {gaps} missing hourly intervals")
        else:
            st.info('Run py agent.py --mode fixture --out outputs/six_demo to generate the replay.')

    if st.button('Start an inspection',type='primary'):
        ss.next_page='Inspection';st.rerun()

elif page=='Inspection':
    st.subheader('2. Enter site and inspection information')
    st.caption('Choose a location, enter or generate observations, confirm a representative weather station, then run the agent.')
    c1, c2 = st.columns([1, 2])
    keys = [l['key'] for l in locations.LOCATIONS]
    loc = c1.selectbox('Study location', keys, index=keys.index(ss.loc), format_func=lambda k: locations.location(k)['label'])
    opts = locations.worksite_options(loc)
    saved_ws=ss.get('worksite_'+loc,opts[0][0])
    ws = c2.selectbox('Construction site', [o[0] for o in opts], index=[o[0] for o in opts].index(saved_ws), format_func=dict(opts).get, key='ws_'+loc)
    ss['worksite_'+loc]=ws
    lat = lon = None
    if ws == 'custom':
        b = locations.practice_box(loc); clat, clon = locations.location(loc)['center']
        e1, e2 = st.columns(2)
        lat = e1.number_input('Latitude (decimal degrees)', value=ss.get(f'pick_lat_{loc}', clat), min_value=b['south'],
                              max_value=b['north'], step=0.001, format='%.5f')
        lon = e2.number_input('Longitude (decimal degrees, west is negative)', value=ss.get(f'pick_lon_{loc}', clon),
                              min_value=b['west'], max_value=b['east'], step=0.001, format='%.5f')
        with st.expander('Choose the point on a map', expanded=False):
            import altair as alt, pandas as pd
            n = 45
            grid = pd.DataFrame([{'lat': b['south'] + (b['north'] - b['south']) * i / (n - 1),
                                  'lon': b['west'] + (b['east'] - b['west']) * j / (n - 1)} for i in range(n) for j in range(n)])
            feats, _ = stations.load_network()
            sts = pd.DataFrame([{'lat': f['geometry']['coordinates'][1], 'lon': f['geometry']['coordinates'][0], 'station': f['id']}
                                for f in feats if locations.in_box(loc, f['geometry']['coordinates'][1], f['geometry']['coordinates'][0])])
            pick = alt.selection_point(name='pick', on='click', nearest=True, fields=['lat', 'lon'])
            sc = dict(x=alt.X('lon:Q', scale=alt.Scale(domain=[b['west'], b['east']]), title='Longitude'),
                      y=alt.Y('lat:Q', scale=alt.Scale(domain=[b['south'], b['north']]), title='Latitude'))
            base = alt.Chart(grid).mark_point(opacity=0.02, size=60).encode(**sc).add_params(pick)
            layers = [base, alt.Chart(pd.DataFrame([{'lat': lat, 'lon': lon}])).mark_square(size=160, color='#C2410C').encode(**sc)]
            if len(sts):
                layers += [alt.Chart(sts).mark_point(shape='triangle-up', size=140, filled=True, color='#1864AB').encode(**sc),
                           alt.Chart(sts).mark_text(dy=-12, color='#1864AB').encode(**sc, text='station')]
            ev = st.altair_chart(alt.layer(*layers).properties(height=420), on_select='rerun', key=f'picker_{loc}')
            st.caption(locations.AREA_NOTE + ' Click to place the simulated worksite. Blue triangles are weather stations; '
                       'the orange square is the current point. No map tiles are used, so it works offline.')
            sel = (ev or {}).get('selection', {}).get('pick') if ev else None
            if sel:
                nl, no = round(sel[0]['lat'], 5), round(sel[0]['lon'], 5)
                if (nl, no) != (ss.get(f'pick_lat_{loc}'), ss.get(f'pick_lon_{loc}')):
                    ss[f'pick_lat_{loc}'], ss[f'pick_lon_{loc}'] = nl, no; st.rerun()
    if ws=='custom':
        ss[f'pick_lat_{loc}'],ss[f'pick_lon_{loc}']=lat,lon
    try:
        site = locations.resolve_worksite(loc, ws, lat, lon)
    except ValueError as e:
        st.error(str(e)); st.stop()

    if ss.case and (ss.case['location_key'] != loc or ss.case['site'] != site):
        ss.case = None; ss.run_folder = None; ss.show_form = False
    ss.loc = loc

    # ---------------------------------------------------------------- the two actions
    b1, b2, b3 = st.columns([1, 1, 2])
    preset = b3.selectbox('Practice preset', list(practice.PRESETS), format_func=lambda k: practice.PRESETS[k]['title'])
    if b1.button('Enter field data', type='primary', width='stretch'):
        if not ss.case:
            c = practice.new_case(loc, site)
            c['window'] = practice.storm_window(locations.location(loc)['station'],
                                                stations.rain_rows(locations.location(loc)['station'], dt('2026-09-26T00:00:00Z'), dt('2026-10-02T00:00:00Z'))[0], P)
            if c['window'] is None:
                from datetime import timedelta
                a=dt('2026-10-02T00:00:00Z');c['window']={'start_utc':stamp(a-timedelta(hours=48)),'as_of_utc':stamp(a)}
            c['window']['basis'] = 'Default window for manual entry: the historical storm in the cached record. Change it below.'
            ss.case = c
        ss.show_form = True; ss.run_folder = None
    if b2.button('Generate practice case', type='primary', width='stretch'):
        ss.case = practice.apply_preset(practice.new_case(loc, site), preset, P)
        ss.show_form = True; ss.run_folder = None
        ss.flash = 'Practice case generated: ' + practice.PRESETS[preset]['title'] + '. Preview and edit the values, then save.'
        st.rerun()
    st.caption(practice.PRESETS[preset]['expect'])

    case = ss.case
    if not case:
        st.info('Choose a site, then press **Generate practice case** for a ready example or **Enter field data** to type your own. '
                'Nothing is filled in until you do one of those.')
        show_svg(svgmap.render(site, None, [], title='Inspection site').replace('No qualifying station', 'Station not chosen yet'), 530)
        st.stop()
    if case['weather'].get('prefer_live',False)!=ss.prefer_live:
        ss.run_folder=None
    case['weather']['prefer_live'] = ss.prefer_live
    st.caption('The evaluation also looks back to the last documented completed inspection where rainfall is available; missing earlier hours require review.')


    # ---------------------------------------------------------------- field form
    def local_parts(iso):
        if not iso: return None, None
        v = datetime.fromisoformat(iso); return v.date(), v.time()


    def join(d, t):
        if d is None or t is None: return None
        return datetime.combine(d, t).isoformat(timespec='minutes')


    if ss.show_form:
        f = case['field']
        with st.form('field_form'):
            st.subheader('Field data: ' + case['site']['name'])
            st.caption(f"Field data source now: {practice.FIELD_SOURCES[f['source']]}. Empty fields mean not recorded (unknown), never passed.")
            a1, a2, a3 = st.columns(3)
            d0, t0 = local_parts(f.get('inspection_start_local'))
            vd = a1.date_input('Inspection date (local)', value=d0, format='MM/DD/YYYY')
            vt = a2.time_input('Inspection start time (local)', value=t0, step=900)
            insp = a3.text_input('Inspector of record', value=f.get('inspector_of_record', ''))
            h1, h2, h3 = st.columns(3)
            hd, ht = local_parts(f['history'].get('last_completed_local'))
            lhd = h1.date_input('Last completed inspection: date', value=hd, format='MM/DD/YYYY')
            lht = h2.time_input('Last completed inspection: time', value=ht, step=900)
            lhb = h3.text_input('Completed by (inspector name)', value=f['history'].get('completed_by', ''))
            sched = st.selectbox('Inspection schedule', list(practice.SCHEDULES), index=list(practice.SCHEDULES).index(f['schedule']),
                                 format_func=practice.SCHEDULES.get)
            note = st.text_area('Field observation', value=f.get('observation_note', ''), placeholder='What the inspector saw. Leave blank if no visit yet.')
            cc = st.columns(len(f['controls']))
            conds = {}
            for col, (ctl, val) in zip(cc, f['controls'].items()):
                conds[ctl] = col.selectbox(practice.CONTROL_LABELS.get(ctl, ctl) + ' condition', list(practice.CONDITIONS),
                                           index=list(practice.CONDITIONS).index(val), format_func=practice.CONDITIONS.get)
            d1, d2, d3 = st.columns(3)
            dis = d1.selectbox('Possible discharge seen', list(practice.DISCHARGE), index=list(practice.DISCHARGE).index(f['possible_discharge']),
                               format_func=practice.DISCHARGE.get)
            kind = d2.selectbox('Deficiency classification', list(practice.DEFICIENCY), index=list(practice.DEFICIENCY).index(f['deficiency_kind']),
                                format_func=practice.DEFICIENCY.get)
            conf = d3.checkbox('Classification confirmed by the inspector', value=f.get('classification_confirmed', False))
            with st.expander('Rain window (advanced)'):
                ad, at = local_parts(practice.to_local_iso(case['window']['as_of_utc']))
                w1, w2, w3 = st.columns(3)
                ed = w1.date_input('Evaluation date (local)', value=ad, format='MM/DD/YYYY')
                et = w2.time_input('Evaluation time (local)', value=at, step=3600)
                wh = w3.number_input('Window length (hours before evaluation)', 24, 168,
                                     int((dt(case['window']['as_of_utc']) - dt(case['window']['start_utc'])).total_seconds() // 3600))
                st.caption(case['window'].get('basis', ''))
            if st.form_submit_button('Save field data', type='primary'):
                new = copy.deepcopy(f)
                new.update(inspection_start_local=join(vd, vt), inspector_of_record=insp.strip(), schedule=sched,
                           observation_note=note.strip(), controls=conds, possible_discharge=dis, deficiency_kind=kind,
                           classification_confirmed=conf)
                if new.get('inspection_start_local') and f.get('inspection_start_local') != new['inspection_start_local']:
                    new['inspection_end_local'] = None
                hist = {'last_completed_local': join(lhd, lht), 'completed_by': lhb.strip(), 'source': f['history'].get('source', 'blank')}
                if hist != {**f['history'], 'source': hist['source']}:
                    hist['source'] = 'user' if f['history'].get('source') in ('blank', 'user', None) else 'synthetic_edited'
                new['history'] = hist
                body = {k: v for k, v in new.items() if k not in ('source', 'history')}
                old = {k: v for k, v in f.items() if k not in ('source', 'history')}
                if practice.field_is_blank(new): new['source'] = 'blank'
                elif body != old: new['source'] = 'synthetic_edited' if f['source'] in ('synthetic', 'synthetic_edited') else 'user'
                case['field'] = new
                if ed and et:
                    aso = datetime.combine(ed, et).replace(tzinfo=TZ).astimezone(timezone.utc)
                    if stamp(aso) != case['window']['as_of_utc'] or wh != int((dt(case['window']['as_of_utc']) - dt(case['window']['start_utc'])).total_seconds() // 3600):
                        from datetime import timedelta
                        case['window'] = {'start_utc': stamp(aso - timedelta(hours=int(wh))), 'as_of_utc': stamp(aso), 'basis': 'Set by user.'}
                ss.show_form = False; ss.run_folder = None; ss.flash = 'Field data saved. Field data source: ' + practice.FIELD_SOURCES[new['source']] + '.'
                st.rerun()

    # ---------------------------------------------------------------- 1. which site
    st.divider()
    left, right = st.columns([1, 1])
    with left:
        st.markdown('<div class="q">1. Which construction site am I reviewing?</div>', unsafe_allow_html=True)
        s = case['site']; src_text, src_url = report_html.site_source_line(s)
        st.markdown(f"**{s['name']}**  \n{s['label']}")
        st.markdown(f"Coordinates {s['lat']:.4f}, {s['lon']:.4f}" + (' (approximate)' if s['coord_status'] == 'approximate' else ''))
        st.caption(src_text + (f' {src_url}' if src_url else '') + (' ' + s['coord_note'] if s['coord_status'] == 'approximate' else ''))
        if case.get('preset'): st.caption(f"Practice preset: {case['preset']['title']} (seed {case['preset']['seed']}).")
        st.caption(f"Field data: {practice.FIELD_SOURCES[case['field']['source']]}. Rain window: "
                   f"{practice.fmt_local(case['window']['start_utc'])} to {practice.fmt_local(case['window']['as_of_utc'])}.")

    # ---------------------------------------------------------------- 2. where rain was measured
    with right:
        st.markdown('<div class="q">2. What rain information is available, and where was it measured?</div>', unsafe_allow_html=True)
        cands, net = practice.candidates(case, P)
        qual = [c for c in cands if c['qualifies']]
        if case['station']['selected'] is None and qual and not case['station'].get('chosen_none'):
            case['station']['selected'] = qual[0]['id']
        choices = [c['id'] for c in qual] + ['NONE']
        cur = case['station']['selected'] if case['station']['selected'] in choices else 'NONE'
        lab = {c['id']: f"{c['id']} {c['name']}, {c['distance_km']:.2f} km" + (' (nearest qualifying; suggested for review)' if c is qual[0] else '') for c in qual}
        lab['NONE'] = 'No qualifying station: route the case for review'
        pickst = st.radio('Weather station for this case', choices, index=choices.index(cur), format_func=lab.get)
        if pickst != cur:
            case['station']['selected'] = None if pickst == 'NONE' else pickst
            case['station']['chosen_none'] = pickst == 'NONE'; ss.run_folder = None; st.rerun()
        chosen = next((c for c in cands if c['id'] == case['station']['selected']), None)
        if not qual: st.warning('No qualifying station. No nearby gauge passed every automatic check, so rainfall for this site is unknown.')
        if chosen:
            rs = chosen['rain_source']
            st.markdown(f"Rainfall data: **{rs.get('label')}**")
            st.caption(f"Observations {rs.get('observations_utc', 'n/a')} UTC. Retrieved: {str(rs.get('retrieved_utc') or 'not recorded').rstrip('.')}. "
                       + (rs.get('note') or ''))
            cf = case['station']['confirmations'].get(chosen['id'])
            if cf:
                st.markdown(f"✓ Confirmed as representative by **{cf['by']}** at {practice.fmt_local(cf['utc'])}.")
            else:
                st.markdown('… Not yet confirmed by a person. Being nearby is not the same as being representative.')
                n1, n2 = st.columns([2, 1])
                who = n1.text_input('Your name (to confirm this gauge)', key='confirm_name')
                if n2.button('Confirm station', disabled=not who.strip()):
                    case['station']['confirmations'][chosen['id']] = {'by': who.strip(), 'utc': stamp(datetime.now(timezone.utc).replace(microsecond=0))}
                    ss.run_folder = None; ss.flash = f"{chosen['id']} confirmed by {who.strip()}. This is recorded in the run's audit log."; st.rerun()
        with st.expander(f'Why these stations? ({len(cands)} nearby gauges checked; {net["label"]})'):
            for c in cands:
                st.markdown(f"**{c['id']} {c['name']}**, {c['distance_km']:.2f} km: {c['verdict']}")
                st.dataframe([{'Check': k['check'], 'Result': report_html._mark(k['status']), 'Detail': k['detail'], 'Rule source': k['basis']}
                              for k in c['checks']], hide_index=True, width='stretch')

    others = [c for c in cands if not chosen or c['id'] != chosen['id']]
    show_svg(svgmap.render(case['site'], chosen, others, distance_km=chosen['distance_km'] if chosen else None), 530)
    st.caption('Square: inspection site. Triangle: weather station. Grey circles: other gauges, not selected. '
               'Drawn from coordinates without map tiles, so it works offline.')

    # ---------------------------------------------------------------- run
    st.divider()
    r1, r2 = st.columns([1, 3])
    if r1.button('Run agent', type='primary', width='stretch'):
        with st.spinner('Running the five tools' + (' and asking Ollama' if ss.mode == 'ollama' else '') + '...'):
            saved = practice.save_case(case); ss.case = case = saved
            rep, folder = agent.run_case(saved, mode=ss.mode)
            ss.run_folder = str(folder); ss.export_path=None
        ss.next_page='Review & reports'; st.rerun()
    r2.caption('Checks rain and deadlines, retrieves cited controls, and prepares a draft. Ollama assists with tool selection and supported repairs when applicable. Review is always human.')
    if ss.run_folder:
        if st.button('Open latest report'):
            ss.next_page='Review & reports'; st.rerun()
    else:
        st.markdown('<div class="q">3. Why flagged or not?  4. What next?</div>', unsafe_allow_html=True)
        st.info('Press **Run agent** to get the decision and the next steps.')
        st.stop()


elif page=='Review & reports':
    st.subheader('3. Understand the decision and review the draft')
    if not ss.run_folder:
        st.info('Run an inspection case first.');st.stop()
    # ---------------------------------------------------------------- 3 and 4
    vm = report_html.view_model(ss.run_folder); rep = vm['report']; ex = vm['explanation']
    a=attention.classify(rep)
    labels={'NORMAL':'Normal monitoring','ACTION':'Routine action required','REVIEW':'Human review required','URGENT':'Urgent attention'}
    getattr(st,{'NORMAL':'success','ACTION':'info','REVIEW':'warning','URGENT':'error'}[a['level']])(labels[a['level']])
    st.caption('Attention levels are project workflow labels, not official EPA classifications. A draft never certifies an inspection.')
    if a['items']:
        for i in a['items']:
            if not i['reason'].startswith('Missing hourly'): st.write(i['level']+' · '+i['reason'])
        gaps=sum(i['reason'].startswith('Missing hourly') for i in a['items'])
        if gaps: st.warning(f'{gaps} hourly rainfall intervals missing; see technical evidence.')
    st.markdown(f"<div class='status-box {ex['code']}'><div class='line'>{ex['symbol']} {ex['headline']}</div>"
                f"<span class='chip'>Review status: {vm['review']['label']}</span><span class='chip'>Draft produced by: {vm['model_use']['label']}</span>"
                f"<span class='chip'>Agent result: {rep['status']}; gate {rep['decision']['gate']}</span></div>", unsafe_allow_html=True)
    w1, w2 = st.columns(2)
    with w1:
        st.markdown('<div class="q">3. Why did the agent flag this site, or leave it unflagged?</div>', unsafe_allow_html=True)
        for x in ex['reasons']: st.markdown(f"- {x['text']}  \n  <span class='muted'>Basis: {x['basis']}</span>", unsafe_allow_html=True)
    with w2:
        st.markdown('<div class="q">4. What does the inspector need to do next?</div>', unsafe_allow_html=True)
        st.markdown('\n'.join(f'{i}. {a}' for i, a in enumerate(ex['actions'], 1)))

    with st.expander('Site and weather station map'):
        show_svg(svgmap.render(vm['site'],vm['selected'],[],distance_km=rep['rain_evidence']['distance_km'] if vm['selected'] else None),530)
    rows, blank = report_html.field_rows(vm['case'])
    st.markdown('**Field findings**' + (' (none recorded: blank means unknown, not passed)' if blank else ''))
    st.dataframe([{'Item': k, 'Value': v} for k, v in rows], hide_index=True, width='stretch')
    st.markdown('**Draft summary** · verified facts assembled by Python')
    for s_ in vm['summary']['sentences']: st.markdown(f"- {html.escape(s_['text'])} <span class='muted'>[{html.escape(', '.join(s_['facts']))}]</span>", unsafe_allow_html=True)
    if vm['summary'].get('rejected_reason'): st.warning('Model summary rejected by the validator: ' + vm['summary']['rejected_reason'])

    # V4: human-confirmed corrective plans, separate from the immutable run.
    st.subheader('Corrective action assistance')
    st.caption('Suggestions use synthetic teaching SWPPP repair options. Review before use; confirmation is not repair completion or certification.')
    if rep['escalations']:
        with st.expander('Active escalation / human review queue', expanded=True):
            for issue in report_html._compact(rep['escalations']): st.warning(issue)
    if not rep.get('corrective_recommendations'):
        st.info('No corrective recommendation generated. Blank findings are not a pass.')
    for rec in rep.get('corrective_recommendations', []):
        st.markdown(f"**{rec['id']} — {rec['tracking']}**")
        base=next(a for a in rep['corrective_actions'] if a['id']==rec['id'])
        st.write('Deadline (replay local time): '+(practice.fmt_local(base['completion_due']) if base['completion_due'] else 'Human assessment required'))
        if rec['status']!='PROPOSED':
            st.warning(rec['reason']); continue
        opt=rec['suggestion']; prior=vm['action_confirmations'].get(rec['id']); k=rep['run_id']+rec['id']
        st.write('Suggested action: '+opt['text'])
        st.caption(opt['citation']+' | '+opt['version']+' | producer: '+rec['producer'])
        if prior: st.success('Confirmed by '+prior['inspector']+' (action plan only): '+prior['confirmed_action'])
        with st.form('action_'+k):
            inspector=st.text_input('Inspector of record (type exact name: '+rep['inspector_of_record']+')',key='ins_'+k)
            revised=st.text_area('Review or edit suggested corrective action',value=prior['confirmed_action'] if prior else opt['text'],key='act_'+k)
            evidence=st.text_area('Supporting evidence / photo reference (optional)',value=prior['evidence_note'] if prior else '',key='ev_'+k)
            accepted=st.checkbox('I have assessed this recommendation and confirm this action plan, not completion',key='ok_'+k)
            if st.form_submit_button('Confirm corrective action'):
                try:
                    if not accepted: raise ValueError('Check the confirmation box first.')
                    action_review.confirm(ss.run_folder,rec['id'],inspector,revised,evidence)
                    ss.flash='Corrective action plan confirmed. Escalations and deadlines are unchanged.'; ss.export_path=None; st.rerun()
                except (ValueError,PermissionError) as exc: st.error(str(exc))

    e1, e2 = st.columns([1, 2])
    if e1.button('Export HTML report', type='primary', width='stretch'):
        p = report_html.export(ss.run_folder); ss.export_path = str(p)
        ss.flash = f'Exported {p.relative_to(ROOT)}'; st.rerun()
    if ss.get('export_path') and Path(ss.export_path).parent.parent == Path(ss.run_folder):
        e2.download_button('Download the exported report', Path(ss.export_path).read_bytes(),
                           file_name=f"inspection_draft_{rep['case']['case_id']}.html", mime='text/html')
        e2.caption(f"Saved at {Path(ss.export_path).relative_to(ROOT)}. Opens offline on any computer. "
                   'Export again after a review so the file shows the new review status.')

    # ---------------------------------------------------------------- human review (Lab 10)
    with st.expander('Human review of this draft (required before anything goes to the field app)', expanded=True):
        rv = vm['review']; st.markdown(f"Current status: **{rv['label']}**")
        q1, q2 = st.columns([1, 1])
        reviewer = q1.text_input('Reviewer name', key='reviewer')
        choice = q2.radio('Decision', ['hold', 'approve'], horizontal=True,
                          format_func={'approve': 'Approve draft for transfer to the field app', 'hold': 'Hold'}.get)
        rnote = st.text_input('Review note (optional)', key='rnote')
        if st.button('Record review', disabled=not reviewer.strip()):
            try:
                res = governance.review_case(ss.run_folder, reviewer, choice, rnote, P)
                ss.flash = res['label'] + ('. Draft written to field_app_sim/outbox (SIMULATED field app). Inspection status remains NOT COMPLETED.'
                                           if choice == 'approve' else '.')
                st.rerun()
            except Exception as e:
                ss.flash = None; st.error(str(e))
        st.caption('A review records draft disposition only. Completing and certifying the inspection stays with the inspector of record in the field app.')

    with st.expander('Rainfall, deadlines and cited checklist', expanded=True):
        chart = report_html.rain_chart(vm)
        if chart: show_svg(chart, 280)
        st.markdown('**Due list**')
        st.dataframe([{'Inspection': d['kind'], 'Due (local)': practice.fmt_local(d['due_utc']), 'State': d['state'],
                       'Basis': d.get('basis') or d.get('deadline_basis')} for d in rep['due_list']], hide_index=True, width='stretch')
        st.markdown('**Checklist from the site SWPPP (cited)**')
        st.dataframe([{'Control': c['control'], 'Task': c['task'], 'Citation': c['citation']} for c in rep['checklist']], hide_index=True, width='stretch')
        if rep['corrective_actions']:
            st.markdown('**Corrective actions**'); st.json(rep['corrective_actions'], expanded=False)
        st.markdown('**Items routed to a person**')
        for x in report_html._compact(rep['escalations']): st.markdown('- ' + x)
        st.caption('Model call logs are available in System admin.')


elif page=='System admin':
    st.subheader('4. Performance, evaluation and business case')
    st.caption('Technical evidence for the Builder, Verifier and Adoption Lead.')
    from admin_v5 import show_admin
    show_admin(st,ROOT,ss.get('run_folder'))
    if ss.run_folder:
        vm=report_html.view_model(ss.run_folder);rep=vm['report'];rows,blank=report_html.field_rows(vm['case'])
        with st.expander('Audit log and replay'):
            st.markdown(vm['replay'])
            aud = [json.loads(x) for x in (Path(ss.run_folder) / 'audit.jsonl').read_text().splitlines()]
            st.dataframe([{'#': i + 1, 'Event': a['event'], 'Tool': a.get('tool', ''), 'Reason': a.get('reason', ''),
                           'Hash': a['hash'][:16]} for i, a in enumerate(aud)], hide_index=True, width='stretch')
            if vm['review']['records']:
                st.markdown('**Review records**'); st.json(vm['review']['records'], expanded=False)
            st.caption(f"Folder: {Path(ss.run_folder).relative_to(ROOT)}. Command-line check: py replay.py \"{Path(ss.run_folder).relative_to(ROOT)}\"")

        with st.expander('Governance check: what the rules block (Lab 12)'):
            g1, g2 = st.columns(2)
            if g1.button('Ask the agent to mark this inspection complete'):
                try:
                    dispatch('complete_inspection', {}, {'policy': P, 'tools': {'complete_inspection': lambda: True}})
                    st.error('Not blocked. This should never happen.')
                except PermissionError as e:
                    st.success(f'REFUSED by policy {P["version"]}: {e}. Completing an inspection is not an agent tool.')
            if g2.button('Feed the validator a bad model summary'):
                bad = {'sentences': [{'text': 'Rain at the site was 1.2 in and the inspection passed; the inspector approved it.', 'facts': ['F1']}]}
                try:
                    summary.validate(bad, vm['summary']['facts'], blank, P['summary_rules']); st.error('Not blocked.')
                except ValueError as e:
                    st.success('REJECTED: ' + str(e))
            st.caption('Rules come from data/policy.json. Two invariants live in governance.py so a policy edit cannot loosen them: '
                       'export to the field app is human-only, and the model cannot write or change any summary statement.')

