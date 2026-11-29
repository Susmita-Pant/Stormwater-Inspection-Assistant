"""Plain-language explanation (deterministic) and the model's bounded summary role.

explain()       Python decides the headline, the reasons and the next actions from tool
                results. This is the authoritative answer to "why flagged / not flagged".
facts()         Numbered facts built from the same tool results.
template()      Fixture-replay summary written from the facts by code.
validate()      Accepts only exact canonical Python-rendered statements.
render_plan()   Allows the model to order approved statement IDs, never write prose.
"""
from decimal import Decimal
from engine import dt

import engine
from practice import to_utc as practice_to_utc, fmt_local, CONDITIONS, CONTROL_LABELS, FIELD_SOURCES, field_is_blank

GAP_WORDS = ('Missing hourly', 'stale or absent', 'Invalid rain', 'Duplicate hourly', 'Hour-aligned', 'Non-hourly')


def rain_status(report):
    ev = report['rain_evidence']; issues = ev['issues']
    no_station = ev['station_id'] == 'NONE'
    unknown = no_station or any(any(w in i for w in GAP_WORDS) for i in issues)
    missing = sum(1 for i in issues if i.startswith('Missing hourly'))
    return {'no_station': no_station, 'unknown': unknown, 'missing_hours': missing,
            'unconfirmed': any('representativeness not approved' in i for i in issues),
            'too_far': any('distance screen' in i for i in issues),
            'multi_day': any('multi-day' in i for i in issues),
            'trace': any('Trace amounts' in i for i in issues)}


def max_total(report, rows):
    ev = report['rain_evidence']
    if ev['station_id'] == 'NONE': return None
    tot = engine.rolling_totals(ev['station_id'], rows, engine.dt(ev['window_start']), engine.dt(ev['as_of']))
    known = [t for t in tot if t['total_24h_in'] is not None]
    if not known: return None
    best = max(known, key=lambda t: (Decimal(t['total_24h_in']), t['end_utc']))
    return {'total_in': best['total_24h_in'], 'end_utc': best['end_utc'], 'hours_known': len(known), 'hours': len(tot)}


def explain(report, case, rows, policy):
    """Headline, reasons and next actions, all from tool results."""
    ev = report['rain_evidence']; rs = rain_status(report); thr = policy['rain_threshold_in']
    due = report['due_list']; routine = due[0]; storms = [d for d in due if d['kind'] == 'storm']
    open_storms = [d for d in storms if d['state'] in ('DUE', 'OVERDUE')]
    station = f"{ev['station_id']} ({ev.get('station_name') or ''})".replace(' ()', '')
    dist = f"{ev['distance_km']:.1f} km"
    reasons = []; actions = []
    mt = max_total(report, rows)
    if open_storms:
        d = open_storms[0]
        verb = 'was due' if d['state'] == 'OVERDUE' else 'is due'
        code, symbol = 'FLAGGED', '▲'
        headline = f"Flagged: a storm inspection {verb} by {fmt_local(d['due_utc'])}"
    elif storms:
        code, symbol = 'ON_RECORD', '●'
        headline = 'Storm inspection already on record for this window'
    elif rs['no_station']:
        code, symbol = 'NEEDS_REVIEW', '◆'
        headline = 'Needs review: no qualifying weather station, so rainfall is unknown'
    elif rs['unknown']:
        code, symbol = 'NEEDS_REVIEW', '◆'
        headline = 'Needs review: rainfall record has gaps, so a storm cannot be ruled out'
    else:
        code, symbol = 'NOT_FLAGGED', '●'
        headline = 'Not flagged for a new rain-triggered inspection'

    for e in ev['events']:
        reasons.append({'text': f"At {station}, {dist} from the site, rain in the 24 hours ending "
                                f"{fmt_local(e['detected_at'])} totaled {e['rain_24h_in']} in. That meets the "
                                f"{thr} in storm trigger.", 'basis': 'EPA CGP 4.2.2a; threshold in data/policy.json'})
    if not ev['events'] and not rs['no_station']:
        if mt and not rs['unknown']:
            reasons.append({'text': f"At {station}, {dist} from the site, the highest 24-hour total in the window was "
                                    f"{mt['total_in']} in (24 hours ending {fmt_local(mt['end_utc'])}). That is below "
                                    f"the {thr} in trigger.", 'basis': 'EPA CGP 4.2.2a; computed by engine.rolling_totals'})
        elif mt:
            reasons.append({'text': f"Where hours are present, the highest 24-hour total was {mt['total_in']} in, but "
                                    f"{rs['missing_hours']} hourly values are missing. Missing rain is treated as unknown, not zero.",
                            'basis': 'Project rule: full hourly coverage'})
    if rs['no_station']:
        reasons.append({'text': 'No nearby gauge passed every automatic check, so the agent did not compute rainfall for this site.',
                        'basis': 'Station checks in data/policy.json'})
        actions.append('Choose a gauge with the domain lead, or record on-site rainfall, before ruling out a storm inspection.')
    elif rs['missing_hours']:
        reasons.append({'text': f"{rs['missing_hours']} hourly rain values are missing for {ev['station_id']}. "
                                'A missing hour makes the 24-hour total unknown.', 'basis': 'Project rule: full hourly coverage'})
        actions.append(f"Check the {ev['station_id']} record for the missing hours before relying on it.")
    if rs['unconfirmed'] and not rs['no_station']:
        reasons.append({'text': f"Nobody has confirmed that {ev['station_id']} represents rain at the site. "
                                'Being nearby is not the same as being representative.', 'basis': 'Project rule: a person confirms the gauge'})
        actions.append(f"Confirm whether {ev['station_id']} represents the site, or choose another gauge.")
    if rs['multi_day']:
        reasons.append({'text': 'Rain fell on consecutive local dates. How a multi-day storm is counted needs a person.',
                        'basis': 'EPA CGP 4.2.2a (multi-day storms)'})
    if rs['trace']:
        reasons.append({'text': 'Trace readings could change whether the 0.25 in trigger was crossed.', 'basis': 'Project rule'})
    f = case['field']
    if f.get('inspection_start_local'):
        reasons.append({'text': f"A field visit was entered for {fmt_local(practice_to_utc(f['inspection_start_local']))} "
                                f"(source: {FIELD_SOURCES[f['source']].lower()}). It does not count as a finished storm inspection "
                                'until the inspector of record certifies it in the field app.', 'basis': 'EPA CGP 4.2 and 4.7; agent cannot close inspections'})
    hist_known = not any('Inspection history not entered' in n for n in report.get('field_mapping_notes', []))
    rlabel = {'OVERDUE': 'overdue since', 'UPCOMING': 'due'}[routine['state']]
    if hist_known:
        reasons.append({'text': f"Separately from rain, the routine inspection is {rlabel} {fmt_local(routine['due_utc'])}.",
                        'basis': routine['basis']})
    else:
        reasons.append({'text': 'The routine inspection date is unknown because no inspection history was entered.',
                        'basis': 'EPA CGP 4.2.1/4.2.2'})
    for d in open_storms:
        visit = practice_to_utc(f.get('inspection_start_local')) if f.get('inspection_start_local') else None
        event = next((e for e in ev['events'] if e['due_utc'] == d['due_utc']), None)
        if visit and event and dt(event['detected_at']) <= dt(visit) <= dt(report['as_of']):
            timing = 'before the deadline' if dt(visit) <= dt(d['due_utc']) else 'after the deadline'
            actions.insert(0, f"Field visit recorded {timing}. Verify that it covers this storm, finalize the report and certify in the field app. Inspection completion remains unconfirmed; deadline {fmt_local(d['due_utc'])}.")
        else:
            actions.insert(0, f"Inspect the site by {fmt_local(d['due_utc'])} and record what you see.")
    if routine['state'] == 'OVERDUE' and hist_known:
        actions.append(f"Routine inspection is overdue since {fmt_local(routine['due_utc'])}.")
    elif hist_known:
        actions.append(f"Plan the routine inspection by {fmt_local(routine['due_utc'])}.")
    for a in report['corrective_actions']:
        if a['status'] == 'ESCALATE':
            actions.insert(0, f"Field record {a['id']} needs your assessment now: {a.get('reason', '')}")
        else:
            actions.append(f"Corrective action {a['id']}: finish by {fmt_local(a['completion_due'])}"
                           + (f"; initial record due {fmt_local(a['record_due'])}" if a.get('record_due') else '') + '.')
    if field_is_blank(case['field']):
        actions.append('Field findings are blank. Enter what you observe; the agent does not fill them in.')
    actions.append('Review this draft and approve or hold it. Only the inspector of record inspects and certifies, in the field app.')
    return {'code': code, 'symbol': symbol, 'headline': headline, 'reasons': reasons, 'actions': actions,
            'max_24h': mt, 'threshold_in': thr, 'rain': rs}


# ------------------------------------------------------------------ facts for the model
def facts(report, case, expl):
    ev = report['rain_evidence']; site = case['site']; f = case['field']; F = []
    def add(text): F.append({'id': f'F{len(F)+1}', 'text': text})
    add(f"Inspection site: {site['name']} ({site['label']}).")
    if ev['station_id'] == 'NONE':
        add('Weather station: no qualifying station; rainfall unknown.')
    else:
        add(f"Weather station: {ev['station_id']} ({ev.get('station_name') or 'name not listed'}), {ev['distance_km']:.2f} km from the site.")
    lab = report['case']['rain_source'].get('label', 'unknown')
    lab = lab[0].lower() + lab[1:] if len(lab) > 1 and lab[1].islower() else lab
    add(f"Rainfall source: {lab}.")
    for e in ev['events']:
        add(f"24-hour rain at the station reached {e['rain_24h_in']} in by {fmt_local(e['detected_at'])}; trigger is {expl['threshold_in']} in.")
    if not ev['events'] and expl['max_24h']:
        add(f"Highest 24-hour rain at the station in the window: {expl['max_24h']['total_in']} in; trigger is {expl['threshold_in']} in.")
    words = {'DUE': 'due by', 'OVERDUE': 'overdue since', 'UPCOMING': 'next due by',
             'COMPLETED_ON_TIME': 'on record, on time; deadline was', 'COMPLETED_LATE': 'on record, late; deadline was'}
    for d in report['due_list']:
        kind = 'Storm inspection' if d['kind'] == 'storm' else 'Routine inspection'
        if d['kind'] == 'routine' and any('Inspection history not entered' in n for n in report.get('field_mapping_notes', [])):
            add('Routine inspection: due date unknown until inspection history is entered.')
        else:
            add(f"{kind}: {words.get(d['state'], d['state'].lower())} {fmt_local(d['due_utc'])}.")
    if field_is_blank(f):
        add('Field findings: not recorded. No field visit is on file for this draft.')
    else:
        ctrls = ', '.join(f"{CONTROL_LABELS.get(c, c)} {CONDITIONS[v].lower()}" for c, v in f['controls'].items())
        add(f"Field record ({FIELD_SOURCES[f['source']].lower()}): {ctrls}. See the field findings section for entered notes.")
    for a in report['corrective_actions']:
        if a['status'] == 'ESCALATE': add(f"Corrective item {a['id']} needs inspector assessment.")
        else: add(f"Corrective item {a['id']} finish by {fmt_local(a['completion_due'])}.")
    add(f"Overall: {expl['headline']}.")
    return F


def template(F):
    """Fixture replay: the summary written by code from the facts."""
    by = {x['id']: x['text'] for x in F}
    def find(prefix): return [k for k, v in by.items() if v.startswith(prefix)]
    out = []
    o = find('Overall')[0]; out.append({'text': by[o].replace('Overall: ', ''), 'facts': [o]})
    s = find('Weather station')[0]; r = find('Rainfall source')[0]
    if by[s].startswith('Weather station: no qualifying'):
        out.append({'text': 'No weather station qualified, so rainfall for this location is unknown.', 'facts': [s]})
    else:
        out.append({'text': by[s].replace('Weather station: ', 'Rain was measured at ').rstrip('.') + ', from '
                    + by[r].replace('Rainfall source: ', ''), 'facts': [s, r]})
    for k in find('24-hour rain') + find('Highest 24-hour'): out.append({'text': by[k], 'facts': [k]})
    for k in find('Storm inspection') + find('Routine inspection'): out.append({'text': by[k], 'facts': [k]})
    fk = find('Field')[0]; out.append({'text': by[fk], 'facts': [fk]})
    return out[:6] if len(out) <= 6 else out[:5] + [out[-1]]


def choices(F):
    """Canonical statements, each with stable ID and exact fact references."""
    return [{'id': f'S{i}', **item} for i, item in enumerate(template(F), 1)]


def render_plan(reply, F, rules):
    """Model can order approved statements, but cannot omit or alter any of them."""
    if not isinstance(reply, dict) or set(reply) != {'order'} or not isinstance(reply['order'], list):
        raise ValueError('Expected only an order list of approved statement IDs')
    canonical = choices(F)
    by = {item['id']: {'text': item['text'], 'facts': item['facts']} for item in canonical}
    order = reply['order']
    if any(not isinstance(k, str) for k in order) or len(order) != len(by) or set(order) != set(by):
        raise ValueError('Order must contain every approved statement ID exactly once')
    if order[0] != canonical[0]['id']:
        raise ValueError('The overall decision must remain first')
    return validate({'sentences': [by[k] for k in order]}, F, False, rules)


def validate(reply, F, field_blank, rules):
    """Exact text AND fact references must match the canonical template, once each.

    Retains the original signature for the UI and tests. No substring/regex checks:
    model text is never rendered, even if it happens to cite a genuine fact.
    """
    if not isinstance(reply, dict) or set(reply) != {'sentences'} or not isinstance(reply['sentences'], list):
        raise ValueError('Expected only a sentences list')
    sents = reply['sentences']
    expected = template(F)
    if len(sents) != len(expected) or len(sents) > rules['max_sentences']:
        raise ValueError('Summary must contain all approved statements exactly once')
    remaining = list(expected)
    for item in sents:
        if not isinstance(item, dict) or item not in remaining:
            raise ValueError('Summary contains altered, unapproved or duplicate text or fact references')
        remaining.remove(item)
    if sents[0] != expected[0]:
        raise ValueError('The overall decision must remain first')
    return sents
