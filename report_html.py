"""Inspection draft export: one self-contained HTML file (no scripts, no remote assets).

view_model() is the single source for what the app and the export show, so the two can
never disagree about site, station, inputs, decision or review status.
"""
import json
from datetime import datetime, timezone
from decimal import Decimal
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import engine, svgmap, attention
import presentation as ui
from governance import review_status
from practice import fmt_local, CONDITIONS, CONTROL_LABELS, DISCHARGE, DEFICIENCY, SCHEDULES, field_is_blank

ROOT = Path(__file__).resolve().parent


def view_model(folder):
    folder = Path(folder)
    report = json.loads((folder / 'report.json').read_text())
    sealed = json.loads((folder / 'case_inputs.json').read_text())
    case = sealed['case']; ev = report['rain_evidence']; site = case['site']
    sel = report['case']['selected_station']
    station = None if ev['station_id'] == 'NONE' else {
        'id': ev['station_id'], 'name': ev.get('station_name') or '', 'lat': ev['station_lat'], 'lon': ev['station_lon']}
    conf = (case['station'].get('confirmations') or {}).get(ev['station_id'])
    rev = review_status(folder)
    import action_review
    confirmations = action_review.current(folder)
    try:
        from replay import verify_case
        rp = verify_case(folder); replay_line = (f"Audit chain {rp['audit_chain']}; inputs and outputs {rp['input_output_hashes']}; "
                                                 f"{rp['deterministic_tools_replayed']} deterministic tool results recomputed without the model.")
    except Exception as e:
        replay_line = f'Replay FAILED: {e}'
    audit = [json.loads(x) for x in (folder / 'audit.jsonl').read_text().splitlines()]
    return {'folder': str(folder), 'report': report, 'case': case, 'site': site, 'station': station,
            'selected': sel, 'confirmation': conf, 'rain_source': report['case']['rain_source'],
            'review': rev, 'action_confirmations': confirmations, 'replay': replay_line, 'audit_head': audit[-1]['hash'], 'audit_records': len(audit),
            'explanation': report['explanation'], 'summary': report['summary'], 'model_use': report['model_use'],
            'rows': sealed['data']['rain'], 'policy': sealed['data']['policy']}


def site_source_line(site):
    src = site.get('source') or {}
    if site['kind'] == 'verified_project':
        t = src.get('title') or 'Project page'
        return (f"{src.get('publisher')}: {t}" + (f", project {src['project_number']}" if src.get('project_number') else '')
                + f" (checked {src.get('checked_on')} by {src.get('checked_by') or 'not recorded'})", src.get('url'))
    if site['kind'] == 'reported_project':
        return ('Official NMDOT project source not yet attached. Shown as a named location, not a verified project.', None)
    return ('Simulated worksite for practice. No real construction project is claimed at this point.', None)


def field_rows(case):
    f = case['field']; blank = field_is_blank(f)
    rows = [('Field data source', {'blank': 'None entered. Every finding below is unknown, not passed.'}.get(f['source'], None)
             or {'synthetic': 'Synthetic (practice preset)', 'synthetic_edited': 'Synthetic, edited by user', 'user': 'Entered by user'}[f['source']]),
            ('Inspector of record', f.get('inspector_of_record') or 'Not recorded'),
            ('Visit start (local)', fmt_local(_utc(f.get('inspection_start_local'))) if f.get('inspection_start_local') else 'Not recorded'),
            ('Visit end (local)', fmt_local(_utc(f.get('inspection_end_local'))) if f.get('inspection_end_local') else 'Not recorded')]
    for c, v in f['controls'].items():
        rows.append((CONTROL_LABELS.get(c, c), CONDITIONS[v]))
    rows += [('Possible discharge', DISCHARGE[f['possible_discharge']]),
             ('Deficiency classification', DEFICIENCY[f['deficiency_kind']] + (' (confirmed by inspector)' if f.get('classification_confirmed') else '')),
             ('Field note', f.get('observation_note') or 'Not recorded')]
    return rows, blank


def _utc(local):
    from practice import to_utc
    return to_utc(local)


def history_line(case):
    h = case['field']['history']
    if not h.get('last_completed_local'): return 'Not entered (routine due date unknown)'
    src = {'synthetic': 'synthetic practice record', 'user': 'entered by user', 'blank': ''}.get(h.get('source'), h.get('source'))
    return f"Last completed inspection {fmt_local(_utc(h['last_completed_local']))} by {h['completed_by']} ({src})"


def rain_chart(vm, width=760, height=220):
    """Hourly bars and the rolling 24 h total against the trigger. Values from engine.rolling_totals."""
    ev = vm['report']['rain_evidence']
    if ev['station_id'] == 'NONE': return ''
    tot = engine.rolling_totals(ev['station_id'], vm['rows'], engine.dt(ev['window_start']), engine.dt(ev['as_of']))
    thr = float(vm['policy']['rain_threshold_in'])
    vals = [float(t['total_24h_in']) for t in tot if t['total_24h_in'] is not None] + [float(t['hour_in']) for t in tot if t['hour_in']]
    top = max(vals + [thr * 1.4])
    n = len(tot); L, R, T, B = 46, 12, 14, 34; w = (width - L - R) / max(n, 1)
    def y(v): return T + (height - T - B) * (1 - v / top)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="Hourly rain and 24-hour total" '
           f'style="width:100%;height:auto;font-family:Segoe UI,Helvetica Neue,Arial,sans-serif">',
           f'<rect width="{width}" height="{height}" fill="#fff"/>']
    for g in (0, thr / 2, thr, top):
        out.append(f'<line x1="{L}" x2="{width - R}" y1="{y(g):.1f}" y2="{y(g):.1f}" stroke="#D3DCE0"/>'
                   f'<text x="{L - 6}" y="{y(g) + 4:.1f}" font-size="11" text-anchor="end" fill="#5B6B73">{g:.2f}</text>')
    out.append(f'<line x1="{L}" x2="{width - R}" y1="{y(thr):.1f}" y2="{y(thr):.1f}" stroke="#B35C00" stroke-width="2" stroke-dasharray="6 4"/>'
               f'<rect x="{L + 4}" y="{y(thr) - 19:.1f}" width="150" height="16" fill="#fff" opacity="0.9"/>'
               f'<text x="{L + 8}" y="{y(thr) - 6:.1f}" font-size="12" fill="#B35C00">Trigger {thr:.2f} in per 24 h</text>')
    pts = []
    for i, t in enumerate(tot):
        x = L + i * w
        if t['hour_in'] is None:
            out.append(f'<rect x="{x:.1f}" y="{T}" width="{max(w - 0.5, 1):.1f}" height="{height - T - B}" fill="#F1E3E3"/>')
        elif float(t['hour_in']) > 0:
            out.append(f'<rect x="{x:.1f}" y="{y(float(t["hour_in"])):.1f}" width="{max(w - 0.8, 1):.1f}" '
                       f'height="{height - B - y(float(t["hour_in"])):.1f}" fill="#1864AB" opacity="0.55"/>')
        if t['total_24h_in'] is not None: pts.append(f'{x + w / 2:.1f},{y(float(t["total_24h_in"])):.1f}')
        else:
            if len(pts) > 1: out.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="#1D2B33" stroke-width="2"/>')
            pts = []
        if i % max(12, (n+5)//6) == 0 or i == n-1:
            lt = engine.dt(t['end_utc']).astimezone(ZoneInfo('America/Denver'))
            out.append(f'<text x="{min(width-14,max(L,x)):.1f}" text-anchor="{"end" if x>width-110 else "start"}" y="{height - 14}" font-size="11" fill="#5B6B73">{lt.strftime("%b %d, %I %p").replace(" 0", " ")}</text>')
    if len(pts) > 1: out.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="#1D2B33" stroke-width="2"/>')
    out.append(f'<text x="{L}" y="{height - 1}" font-size="11" fill="#5B6B73">Bars: hourly rain (in). Line: 24 h total (in). Shaded: hour missing. Local time.</text></svg>')
    return ''.join(out)


CSS = """
:root{--ink:#1D2B33;--muted:#5B6B73;--rule:#B8C4C9;--panel:#EEF2F3;--site:#C2410C;--gauge:#1864AB;--flag:#B35C00;--ok:#2B6A3A;--review:#5F3DC4}
*{box-sizing:border-box}body{margin:0;background:#fff;color:var(--ink);font:16px/1.55 "Segoe UI","Helvetica Neue",Arial,sans-serif}
main{max-width:980px;margin:0 auto;padding:28px 22px 60px}
.draftbar{border:2px solid var(--ink);padding:8px 14px;font-weight:600;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
h1{font-size:1.55rem;margin:22px 0 4px}h2{font-size:1.2rem;margin:38px 0 10px;padding-bottom:6px;border-bottom:2px solid var(--ink)}
h3{font-size:1.02rem;margin:22px 0 6px}.meta{color:var(--muted);font-size:.92rem;margin:0}
.status{margin:22px 0 8px;padding:18px 20px;border-left:10px solid var(--ink);background:var(--panel)}
.status .line{font-size:1.45rem;font-weight:700;line-height:1.3}.status.FLAGGED{border-color:var(--flag)}.status.NEEDS_REVIEW{border-color:var(--review)}
.status.NOT_FLAGGED,.status.ON_RECORD{border-color:var(--ok)}.chips{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}
.chip{border:1.5px solid var(--ink);padding:4px 10px;font-size:.92rem;background:#fff}
.grid{display:grid;grid-template-columns:210px 1fr;border-top:1px solid var(--rule)}
.grid>div{padding:12px 6px;border-bottom:1px solid var(--rule)}.grid .q{font-weight:700}
.grid ul,.grid ol{margin:0;padding-left:20px}.basis{color:var(--muted);font-size:.86rem}
figure{margin:16px 0}figcaption{color:var(--muted);font-size:.88rem;margin-top:6px}
table{border-collapse:collapse;width:100%;font-size:.92rem;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--rule);vertical-align:top}th{background:var(--panel)}
.scroll{overflow-x:auto}.nr{color:var(--muted);font-style:italic}.k{white-space:nowrap}
.met{font-weight:600}.failed{font-weight:600}.mark{display:inline-block;min-width:76px}
details{margin:10px 0}summary{cursor:pointer;font-weight:600}code{font-size:.85em;word-break:break-all}
a{color:var(--gauge)}@media (max-width:640px){.grid{grid-template-columns:1fr}.grid .q{border-bottom:none;padding-bottom:0}}
@media print{details{display:block}details>summary{display:none}.draftbar{border-width:1px}}
"""


def _mark(status):
    return {'met': '✓ Met', 'failed': '✗ Failed', 'unknown': '? Unknown', 'pending': '… Pending person'}[status]


def render(vm):
    r = vm['report']; ex = vm['explanation']; site = vm['site']; st = vm['station']; ev = r['rain_evidence']
    rs = vm['rain_source']; case = vm['case']; e = escape
    src_text, src_url = site_source_line(site)
    gen = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    H = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
         f'<title>Inspection draft: {e(site["name"])}</title><style>{CSS}</style></head><body><main>',
         '<div class="draftbar"><span>Draft — inspector review required</span>'
         f'<span>Inspection completion not certified</span></div>',
         f'<h1>Stormwater Inspection Report — {e(site["name"])}</h1>',
         f'<p class="meta">Case {e(r["case"]["case_id"])}. Run {e(r["run_id"][:12])}. Assessment time {e(fmt_local(r["as_of"]))}. '
         f'Exported {e(fmt_local(gen))}. Policy version {e(vm["policy"]["version"])}.</p>',
         f'<section class="status {ex["code"]}"><div class="line">{e(ex["symbol"])} {e(ex["headline"])}</div>'
         f'<div class="chips"><span class="chip">Review status: {e(vm["review"]["label"])}</span>'
         f'<span class="chip">Draft produced by: {e(vm["model_use"]["label"])}</span>'
         f'<span class="chip">{e(ui.GATE.get(r["status"],r["status"]))}</span></div></section>']
    att=attention.classify(r)
    H.append('<h2>Priority and human review</h2><p><strong>'+e(ui.LEVEL[att['level']])+'</strong>. These are workflow priorities, not official regulatory classifications.</p>')
    exceptional=[i for i in att['items'] if i['level'] in ('REVIEW','URGENT')]
    if exceptional:
        H.append('<p><strong>Exceptional review required:</strong> resolve the following with the responsible person.</p><ul>')
        for item in exceptional: H.append('<li>'+e(ui.LEVEL[item['level']]+': '+ui.reason(r,item['reason']))+'</li>')
        H.append('</ul>')
    else: H.append('<p>No exceptional escalation identified.</p>')
    H.append('<p><strong>Mandatory review:</strong> verify findings, confirm any proposed repair plan, and approve or hold the draft. Only the inspector may certify the inspection in the field app.</p>')
    # four questions
    if st:
        conf = vm['confirmation']
        conf_line = (f"Confirmed as representative by {conf['by']} at {fmt_local(conf['utc'])}." if conf and vm['selected'] and vm['selected']['qualifies']
                     else 'Not yet confirmed by a person as representative of the site.')
        rain_html = (f"<strong>{e(st['id'])} {e(st['name'])}</strong>, {ev['distance_km']:.2f} km from the site.<br>"
                     f"Station coordinates {st['lat']:.4f}, {st['lon']:.4f}. {e(conf_line)}<br>"
                     f"Rainfall data: {e(rs.get('label', ''))}.<br><span class='basis'>Observations {e(str(rs.get('observations_utc') or 'see technical evidence'))} (UTC). "
                     f"Retrieved: {e(str(rs.get('retrieved_utc') or 'not recorded').rstrip('.'))}. File: {e(str(rs.get('file') or 'n/a'))}."
                     + (f" Note: {e(rs['note'])}" if rs.get('note') else '') + '</span>')
    else:
        rain_html = '<strong>No qualifying station.</strong> No nearby gauge passed every automatic check, so rainfall for this site is unknown.'
    why = ''.join(f"<li>{e(x['text'])}<div class='basis'>Basis: {e(x['basis'])}</div></li>" for x in ex['reasons'])
    nxt = ''.join(f'<li>{e(ui.reason(r,a))}</li>' for a in ex['actions'] if not a.startswith('Corrective action '))
    H.append('<h2>At a glance</h2><div class="grid">'
             f'<div class="q">Which site?</div><div><strong>{e(site["name"])}</strong> ({e(site["label"])})<br>'
             f'Coordinates {site["lat"]:.4f}, {site["lon"]:.4f}' + (' (approximate; see note)' if site.get('coord_status') == 'approximate' else '') + '<br>'
             f'<span class="basis">{e(src_text)}' + (f' <a href="{e(src_url)}">{e(src_url)}</a>' if src_url else '') +
             (f' Coordinate note: {e(site.get("coord_note", ""))}' if site.get('coord_status') == 'approximate' else '') + '</span></div>'
             f'<div class="q">Where was rain measured?</div><div>{rain_html}</div>'
             f'<div class="q">Why this result?</div><div><ul>{why}</ul></div>'
             f'<div class="q">What next?</div><div><ol>{nxt}</ol></div></div>')
    # map
    others = [c for c in r['case']['candidates'] if not st or c['id'] != st['id']]
    H.append('<h2>Location</h2><figure>' + svgmap.render(site, st, others, distance_km=ev['distance_km'] if st else None,
                                                        title=f"Inspection site {site['name']} and weather station") +
             f'<figcaption>Schematic diagram drawn from coordinates (WGS84). It does not need map tiles or internet. '
             f'Square: inspection site. Triangle: weather station. Dashed line: straight-line distance'
             + (f' of {ev["distance_km"]:.2f} km' if st else '') + '. Grey circles: other nearby gauges that were not selected. '
             f'{e(vm["case"]["location_key"])} practice area is an approximate rectangle, not an official boundary. '
             f'Online check (optional): <a href="https://www.openstreetmap.org/?mlat={site["lat"]}&amp;mlon={site["lon"]}#map=15/{site["lat"]}/{site["lon"]}">site on OpenStreetMap</a>'
             + (f', <a href="https://www.openstreetmap.org/?mlat={st["lat"]}&amp;mlon={st["lon"]}#map=14/{st["lat"]}/{st["lon"]}">station on OpenStreetMap</a>' if st else '')
             + '.</figcaption></figure>')
    # field observations
    rows, blank = field_rows(case)
    H.append('<h2>Field observations</h2>' + ('<p><strong>No field findings recorded.</strong> The agent left these blank. '
                                               'Blank means unknown, not passed.</p>' if blank else ''))
    H.append('<table>' + ''.join(f'<tr><th class="k">{e(k)}</th><td{" class=nr" if v.startswith("Not recorded") else ""}>{e(v)}</td></tr>' for k, v in rows)
             + f'<tr><th class="k">Inspection history</th><td>{e(history_line(case))}</td></tr>'
             + f'<tr><th class="k">Schedule</th><td>{e(SCHEDULES[case["field"]["schedule"]])}</td></tr></table>')
    # Technical evidence remains accessible separately.
    # technical evidence
    H.append('<details><summary>Rainfall calculation and station checks</summary>')
    thr = vm['policy']['rain_threshold_in']
    calc = [f"Rule: a storm inspection is due within 24 hours of a storm of {thr} in or more (EPA CGP 4.2.2a), for sites on the 14-day schedule. "
            "The 24-hour total is the sum of 24 consecutive hourly values at the selected station. Any missing hour makes that total unknown."]
    for ev_ in ev['events']:
        calc.append(f"Crossing: 24 h total {ev_['rain_24h_in']} in for the 24 hours ending {fmt_local(ev_['detected_at'])} "
                    f"(≥ {thr} in). Deadline basis: {ev_['deadline_basis']}. Due {fmt_local(ev_['due_utc'])}.")
    if ex.get('max_24h'):
        m = ex['max_24h']
        calc.append(f"Highest known 24 h total in the window: {m['total_in']} in, ending {fmt_local(m['end_utc'])} "
                    f"({m['hours_known']} of {m['hours']} hourly totals computable).")
    H.append('<h3>Trigger calculation</h3>' + ''.join(f'<p>{e(c)}</p>' for c in calc))
    chart = rain_chart(vm)
    if chart:
        H.append(f'<figure>{chart}<figcaption>Rain window {e(fmt_local(ev["window_start"]))} to {e(fmt_local(ev["as_of"]))}. '
                 f'Source: {e(rs.get("label", ""))}.</figcaption></figure>')
    H.append('<h3>Station selection</h3><p class="meta">Automatic checks decide whether a station qualifies. Qualifying is not approval; '
             'a person confirms. "Classroom assumption" rules come from data/policy.json and are not EPA limits.</p>')
    for c in r['case']['candidates']:
        chosen = st and c['id'] == st['id']
        H.append(f"<details{' open' if chosen else ''}><summary>{e(c['id'])} {e(c['name'])}, {c['distance_km']:.2f} km: "
                 f"{e(c['verdict'])}{' (selected)' if chosen else ''}</summary><div class='scroll'><table><tr><th>Check</th><th>Result</th><th>Detail</th><th>Rule source</th></tr>"
                 + ''.join(f"<tr><td>{e(k['check'])}</td><td class='{k['status']}'><span class='mark'>{_mark(k['status'])}</span></td>"
                           f"<td>{e(k['detail'])}</td><td class='basis'>{e(k['basis'])}</td></tr>" for k in c['checks'])
                 + '</table></div></details>')
    H.append('</details><h2>Inspection deadlines</h2><table><tr><th>Inspection</th><th>Due (local)</th><th>State</th><th>Basis</th></tr>'
             + ''.join(f"<tr><td>{e(d['kind'])}</td><td>{e(fmt_local(d['due_utc']))}</td><td>{e(ui.STATE.get(d['state'],d['state']))}</td><td class='basis'>"
                       f"{e(d.get('basis') or d.get('deadline_basis', ''))}</td></tr>" for d in r['due_list']) + '</table>')
    H.append('<h2>Site inspection checklist</h2><table><tr><th>Control</th><th>Task</th><th>Citation</th><th>Observed condition</th></tr>'
             + ''.join(f"<tr><td>{e(CONTROL_LABELS.get(c['control'], c['control']))}</td><td>{e(c['task'])}</td><td class='k'>{e(c['citation'])}</td>"
                       f"<td>{e(CONDITIONS[case['field']['controls'].get(c['control'], 'not_recorded')])}</td></tr>" for c in r['checklist'])
             + '</table><p class="basis">SWPPP clauses are the project\'s synthetic teaching plan (teaching-v1), not the actual project SWPPP.</p>')
    H.append('<h2>Corrective actions</h2>')
    if not r['corrective_actions']: H.append('<p>No corrective action recorded. Blank findings are not a pass.</p>')
    recs={a['id']:a for a in r.get('corrective_recommendations',[])}
    for a in r['corrective_actions']:
        H.append('<h3>'+e(a['id']+' — '+a.get('note','Deficiency'))+'</h3><p><strong>'+e(ui.action_status(a))+'</strong></p>')
        H.append('<table>'+''.join(f'<tr><th>{e(k)}</th><td>{e(v)}</td></tr>' for k,v in [
            ('Immediate action',a.get('immediate_action') or 'Inspector assessment required'),
            ('Discovered',fmt_local(a.get('discovered_at'))),
            ('Documentation due',fmt_local(a['record_due']) if a.get('record_due') else 'Requires assessment'),
            ('Repair due',fmt_local(a['completion_due']) if a.get('completion_due') else 'Requires assessment'),
            ('Permit references','; '.join(x for x in (a.get('citation'),a.get('record_citation')) if x) or 'See assessment reason'),
        ])+'</table>')
        rec=recs.get(a['id']); conf=vm['action_confirmations'].get(a['id'])
        opt=rec.get('suggestion') if rec else None
        if opt:
            H.append('<p><strong>Recommended repair:</strong> '+e(opt['text'])+'<br><span class="basis">Source: '+e(ui.source_label(opt))+'; '+('AI-assisted selection' if rec['producer']=='ollama' else 'Fixture replay')+'.</span></p>')
        elif rec or a.get('reason'):
            H.append('<p><strong>Human assessment required:</strong> '+e((rec or {}).get('reason') or a.get('reason') or 'Review the field findings.')+'</p>')
        if conf:
            H.append('<p><strong>Inspector-confirmed plan:</strong> '+e(conf['confirmed_action'])+'<br>Confirmed by '+e(conf['inspector'])+' at '+e(fmt_local(conf['utc']))+'; '+('human-edited; source applies to original suggestion only' if conf['edited'] else 'unchanged suggestion')+'<br>Evidence: '+e(conf['evidence_note'] or 'Not supplied')+'</p>')
        elif opt: H.append('<p>Awaiting inspector confirmation of repair plan.</p>')
        H.append('<p class="basis">Plan confirmation is not proof of repair completion or inspection certification.</p>')
    H.append('<details><summary>Technical audit and model details</summary>')
    sm=vm['summary']
    H.append('<h3>Verified summary</h3><ul>'+''.join(f"<li>{e(x['text'])} [{e(', '.join(x['facts']))}]</li>" for x in sm['sentences'])+'</ul>')
    mu = vm['model_use']
    H.append('<h3>Model use</h3><p>' + e(mu['label']) + f". Requested mode: {e(mu['requested'])}; mode used: {e(mu['effective'])}; configured model: {e(mu['model'])}.</p>")
    if mu['calls']:
        H.append('<div class="scroll"><table><tr><th>Purpose</th><th>OK</th><th>Seconds</th><th>Server model</th><th>Tokens</th><th>Ollama total_duration (ns)</th></tr>'
                 + ''.join(f"<tr><td>{e(c['purpose'])}</td><td>{'yes' if c['ok'] else 'no: ' + e(c.get('error', ''))}</td><td>{c.get('seconds')}</td>"
                           f"<td>{e(str(c.get('server_model')))}</td><td>{c.get('tokens')}</td><td>{c.get('total_duration_ns')}</td></tr>" for c in mu['calls'])
                 + '</table></div>')
    rv = vm['review']
    H.append('</details><h2>Review and transfer</h2><p>' + e(rv['label']) + (f" at {e(fmt_local(rv['utc']))}." if rv.get('utc') else '.')
             + (f" Note: {e(rv['note'])}" if rv.get('note') else '') + '</p>'
             f"<p>{e(vm['replay'])} Audit records: {vm['audit_records']}. Last audit hash <code>{e(vm['audit_head'])}</code>.</p>"
             f"<p class='basis'>Field app connection: SIMULATED. The agent read {e(r['case']['field_app_export']['file'])}; "
             "a draft is written to field_app_sim/outbox only after a named person approves it.</p>")
    H.append('<h3>What this draft does not do</h3><ul>' + ''.join(f'<li>{e(x)}</li>' for x in r['limitations'] + [
        'It does not inspect the site, decide that a permit was violated, or certify anything.',
        'Rain at the gauge is not rain at the site. The selected gauge is only as good as the person who confirmed it.',
        'The 10 km distance screen and 2 h freshness screen are classroom assumptions, not EPA rules.']) + '</ul>')
    H.append('<h3>Sources</h3><ul><li>EPA 2022 Construction General Permit, Parts 4 and 5 (cached in sources/epa_2022_cgp.pdf).</li>'
             '<li>Iowa Environmental Mesonet, NM_ASOS network station list and hourly precipitation: https://mesonet.agron.iastate.edu/</li>'
             '</ul></main></body></html>')
    return ''.join(H)


def _compact(issues):
    miss = [i for i in issues if i.startswith('Missing hourly rain interval ending ')]
    rest = [i for i in issues if i not in miss]
    if miss:
        rest.insert(0, f"Missing hourly rain intervals: {len(miss)} (first ends {miss[0].split('ending ')[1]}, last ends {miss[-1].split('ending ')[1]})")
    return rest


def export(folder, name='inspection_report.html'):
    vm = view_model(folder)
    out = Path(folder) / 'exports'; out.mkdir(exist_ok=True)
    p = out / name; p.write_text(render(vm), encoding='utf-8')
    return p


if __name__ == '__main__':
    import sys
    print(export(sys.argv[1]))
