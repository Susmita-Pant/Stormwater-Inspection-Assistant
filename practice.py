"""Practice cases: one site, one rain window, one set of field observations.

Practice records live in practice/cases/, separate from the six-site data in data/.
Every part of a case carries its own source label:
  site      verified project / named but unverified / simulated worksite
  rainfall  cached IEM observations / live IEM download / SYNTHETIC (practice preset)
  field     blank (unknown) / synthetic (practice preset) / entered by user

A blank field finding means "not recorded", never "passed".
"""
import copy, hashlib, json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import engine, locations, stations
from engine import dt, stamp

ROOT = Path(__file__).resolve().parent
CASES = ROOT / 'practice' / 'cases'
TZ = 'America/Denver'
NOT_RECORDED = 'not_recorded'
CONDITIONS = {NOT_RECORDED: 'Not recorded', 'working': 'Working as intended',
              'needs_maintenance': 'Needs maintenance', 'failed': 'Failed or missing'}
DISCHARGE = {NOT_RECORDED: 'Not recorded', 'no': 'No', 'yes': 'Yes, possible discharge'}
DEFICIENCY = {NOT_RECORDED: 'Not recorded', 'routine': 'Routine maintenance',
              'minor_corrective': 'Minor corrective action', 'major_corrective': 'Major corrective action'}
SCHEDULES = {'biweekly_rain': 'Every 14 days and within 24 h of a 0.25 in storm (CGP 4.2.2)',
             'weekly': 'Every 7 days (CGP 4.2.1)'}
CONTROL_LABELS = {'silt_fence': 'Silt fence', 'inlet_protection': 'Inlet protection', 'stabilized_exit': 'Stabilized exit'}
FIELD_SOURCES = {'blank': 'No field data entered (unknown)', 'synthetic': 'Synthetic field record (practice preset)',
                 'synthetic_edited': 'Synthetic field record, edited by user', 'user': 'Entered by user'}
PRACTICE_INSPECTOR = 'Practice inspector (synthetic)'

PRESETS = {
    'rain_no_visit': {
        'title': 'Before a storm inspection',
        'expect': 'A storm at the gauge crosses 0.25 in. No one has visited, so every field finding stays blank.'},
    'issue_needs_review': {
        'title': 'After a field visit — damaged silt fence',
        'expect': 'Same storm. A synthetic field note records a failed silt fence, so a corrective deadline is computed and the draft waits for a person.'},
    'no_new_rain_trigger': {
        'title': 'Routine schedule — no qualifying storm',
        'expect': 'Rain in the window stays below 0.25 in. The routine 14-day inspection still appears on the due list.'},
}
NOTES = [
    'Silt fence along the north perimeter is undercut and leaning after the storm; sediment is about half the fence height.',
    'Silt fence on the downslope edge has a torn section about 3 m long; sediment has moved past the tear onto the shoulder.',
    'Silt fence posts on the east side are down and the fabric is flat; sediment has built up behind the remaining fence.',
]


# ------------------------------------------------------------------ time helpers
def to_utc(local_iso, tz=TZ):
    if not local_iso: return None
    v = datetime.fromisoformat(local_iso)
    if v.tzinfo is None: v = v.replace(tzinfo=ZoneInfo(tz))
    return stamp(v)


def to_local_iso(utc_iso, tz=TZ):
    if not utc_iso: return None
    return dt(utc_iso).astimezone(ZoneInfo(tz)).replace(tzinfo=None).isoformat(timespec='minutes')


def fmt_local(utc_iso, tz=TZ, with_zone=True):
    """Readable local time, e.g. 'Tue Sep 29, 2026, 10:00 AM MDT'."""
    if not utc_iso: return 'Not recorded'
    v = dt(utc_iso).astimezone(ZoneInfo(tz))
    s = v.strftime('%a %b %d, %Y, %I:%M %p').replace(' 0', ' ')
    return s + (' ' + v.tzname() if with_zone else '')


# ------------------------------------------------------------------ case skeleton
def blank_field(controls):
    return {'source': 'blank', 'inspector_of_record': '', 'inspection_start_local': None, 'inspection_end_local': None,
            'schedule': 'biweekly_rain',
            'history': {'last_completed_local': None, 'completed_by': '', 'source': 'blank'},
            'observation_note': '', 'controls': {c: NOT_RECORDED for c in controls},
            'possible_discharge': NOT_RECORDED, 'deficiency_kind': NOT_RECORDED, 'classification_confirmed': False}


def new_case(location_key, site):
    return {'schema': 'practice-case/1', 'record_kind': 'practice', 'case_id': None, 'location_key': location_key,
            'site': site, 'timezone': TZ, 'window': None, 'preset': None,
            'weather': {'prefer_live': False, 'synthetic': None},
            'station': {'selected': None, 'confirmations': {}},
            'field': blank_field(site['controls'])}


def field_is_blank(field):
    return (not field.get('observation_note') and not field.get('inspection_start_local')
            and all(v == NOT_RECORDED for v in field['controls'].values())
            and field.get('possible_discharge') == NOT_RECORDED and field.get('deficiency_kind') == NOT_RECORDED)


# ------------------------------------------------------------------ preset windows
def _stub(station_id, policy):
    return {'id': 'STUB', 'lat': 0, 'lon': 0, 'timezone': TZ, 'workdays': [0, 1, 2, 3, 4], 'open': '07:00', 'close': '17:00',
            'holidays': [], 'station': {'id': station_id, 'lat': 0, 'lon': 0, 'approved_by': 'window search', 'source': ''}}


def _hours(rows):
    return sorted({dt(r['end_utc']) for r in rows})


def storm_window(station_id, rows, policy):
    """Earliest evaluation time 6 h after a 0.25 in crossing whose 48 h window (plus 24 h
    lookback) has every hour present. Falls back to the earliest crossing with gaps."""
    hrs = _hours(rows)
    if not hrs: return None
    first_gappy = None
    for a in hrs:
        if a - timedelta(hours=71) < hrs[0]: continue
        ev = engine.rain_check(_stub(station_id, policy), rows, a, a - timedelta(hours=48), policy)
        if not any(dt(e['detected_at']) == a - timedelta(hours=6) for e in ev['events']): continue
        gaps = any(i.startswith('Missing') or 'stale' in i for i in ev['issues'])
        if gaps:
            first_gappy = first_gappy or a; continue
        return _storm(a, policy, False)
    return _storm(first_gappy, policy, True) if first_gappy else None


def _storm(a, policy, gaps):
    return {'start_utc': stamp(a - timedelta(hours=48)), 'as_of_utc': stamp(a),
            'basis': f"Storm in the cached record: a 24 h total reached the {policy['rain_threshold_in']} in threshold at "
                     f"{stamp(a - timedelta(hours=6))}; evaluated 6 h later." + (' This window has missing hours.' if gaps else '')}


def quiet_window(station_id, rows, policy):
    """Earliest 48 h window with full data, no storm event and no review issue."""
    hrs = _hours(rows)
    for strict in (True, False):
        for as_of in hrs:
            start = as_of - timedelta(hours=48)
            if start - timedelta(hours=23) < hrs[0]: continue
            ev = engine.rain_check(_stub(station_id, policy), rows, as_of, start, policy)
            if ev['events']: continue
            gaps = [i for i in ev['issues'] if i.startswith('Missing') or 'stale' in i]
            if (strict and not ev['issues']) or (not strict and not gaps):
                return {'start_utc': stamp(start), 'as_of_utc': stamp(as_of),
                        'basis': 'Earliest 48 h window in the cached record with every hour present and no 24 h total '
                                 f"at or above {policy['rain_threshold_in']} in."}
    return None


def synthetic_series(station_id, storm=False):
    """Synthetic hourly rain for a preset the cached record cannot support. Always labeled."""
    as_of = dt('2026-09-28T18:00:00Z'); start = as_of - timedelta(hours=48)
    wet = {as_of - timedelta(hours=8): '0.12', as_of - timedelta(hours=7): '0.10', as_of - timedelta(hours=6): '0.08'} if storm else {}
    t = as_of - timedelta(days=6,hours=24); first=t; rows = []
    while t <= as_of:
        rows.append({'station_id': station_id, 'start_utc': stamp(t - timedelta(hours=1)), 'end_utc': stamp(t),
                     'rain_in': wet.get(t, '0.00'), 'units': 'in', 'quality': 'ok'})
        t += timedelta(hours=1)
    why = ('has missing hours in every storm window' if storm else 'has no 48 h window that is both dry and gap-free')
    meta = {'kind': 'synthetic', 'label': f'SYNTHETIC rainfall for practice (not {station_id} observations)',
            'note': f'The cached {station_id} record {why}, so this preset uses a synthetic series. It does not describe real weather.',
            'observations_utc': f'{stamp(first)} to {stamp(as_of)}'}
    win = {'start_utc': stamp(start), 'as_of_utc': stamp(as_of),
           'basis': 'Synthetic ' + ('storm (0.30 in over 3 hours, crossing 6 h before evaluation).' if storm else 'dry series.')}
    return rows, meta, win


# ------------------------------------------------------------------ presets
def apply_preset(case, preset, policy, recent=False):
    """Fill an editable case in one click. Deterministic: same location + preset = same case."""
    if preset not in PRESETS: raise KeyError(preset)
    case = copy.deepcopy(case)
    loc = locations.location(case['location_key']); sid = loc['station']
    if recent:
        rows, meta = stations.rain_rows(sid, dt('2026-11-16T07:00:00Z'), dt('2026-11-23T07:00:00Z'), prefer_live=False)
    else:
        rows, meta = stations.rain_rows(sid, dt('2026-09-26T00:00:00Z'), dt('2026-10-02T00:00:00Z'), prefer_live=False)
    case['weather'] = {'prefer_live': False, 'synthetic': None}
    storm = preset != 'no_new_rain_trigger'
    if recent:
        # Select the November 17 ABQ event, not a storm before the replay.
        finder=storm_window if storm else quiet_window
        # The 48 h display + 24 h lookback need earlier observations; explicitly select
        # the event from the full cache and target window, not from truncated history.
        if storm:
            ev=engine.rain_check(_stub(sid,policy),rows,dt('2026-11-23T07:00:00Z'),dt('2026-11-16T07:00:00Z'),policy)
            win=None
            for e in ev['events']:
                a=dt(e['detected_at'])+timedelta(hours=6)
                if preset == 'issue_needs_review':
                    local=a.astimezone(ZoneInfo(TZ))
                    if local.hour < 10:
                        a=local.replace(hour=10,minute=0,second=0,microsecond=0).astimezone(timezone.utc)
                chk=engine.rain_check(_stub(sid,policy),rows,a,a-timedelta(hours=48),policy)
                if not any('Missing hourly' in i or 'stale' in i for i in chk['issues']):
                    win={'start_utc':stamp(a-timedelta(hours=48)), 'as_of_utc':stamp(a), 'basis': 'Historical storm window; assessment after the threshold crossing.'};break
            if win is None: win=finder(rows=rows,station_id=sid,policy=policy)
        else:
            dry=[r for r in rows if dt('2026-11-20T07:00:00Z') < dt(r['end_utc']) <= dt('2026-11-28T07:00:00Z')]
            win=finder(sid,dry,policy) or finder(sid,rows,policy)
        if win is None or 'missing hours' in win.get('basis',''):
            raise ValueError('No suitable complete real November window for this preset. Select Albuquerque for the storm demonstration, choose the dry preset, or enter your own dates.')
    else:
        win = storm_window(sid, rows, policy) if storm else quiet_window(sid, rows, policy)
    if win is None or 'missing hours' in win.get('basis', ''):
        srows, smeta, win = synthetic_series(sid, storm)
        case['weather']['synthetic'] = {'station_id': sid, 'rows': srows, 'meta': smeta}
    case['window'] = win
    as_of = dt(win['as_of_utc']); idx = [l['key'] for l in locations.LOCATIONS].index(case['location_key'])
    f = blank_field(case['site']['controls'])
    f['schedule'] = 'biweekly_rain'
    hist_days = 13 if preset == 'no_new_rain_trigger' else 5
    last = (as_of - timedelta(days=hist_days)).astimezone(ZoneInfo(TZ)).replace(hour=10, minute=0, second=0)
    if recent or preset=='no_new_rain_trigger':
        # Independent synthetic practice visit at the beginning of this window.
        # The real dashboard has separate records and no post-storm ABQ completion.
        last=dt(win['start_utc']).astimezone(ZoneInfo(TZ))
    f['history'] = {'last_completed_local': last.replace(tzinfo=None).isoformat(timespec='minutes'),
                    'completed_by': PRACTICE_INSPECTOR, 'source': 'synthetic'}
    if preset == 'issue_needs_review':
        visit = as_of - timedelta(hours=2)
        f.update(source='synthetic', inspector_of_record=PRACTICE_INSPECTOR,
                 inspection_start_local=to_local_iso(stamp(visit)),
                 inspection_end_local=to_local_iso(stamp(visit + timedelta(minutes=50))),
                 observation_note=NOTES[idx % len(NOTES)], possible_discharge='no',
                 deficiency_kind='major_corrective', classification_confirmed=True)
        f['controls'] = {c: 'working' for c in case['site']['controls']}
        f['controls']['silt_fence'] = 'failed'
    else:
        f['source'] = 'blank'
    case['field'] = f
    case['preset'] = {'key': preset, 'title': PRESETS[preset]['title'], 'seed': f'{preset}:{case["location_key"]}:' + ('november-real' if recent else 'v1')}
    case['station'] = {'selected': None, 'confirmations': {}}
    return case


# ------------------------------------------------------------------ field form -> engine records
def field_to_records(case):
    """Translate the field form into the engine's inspection and deficiency records.
    Returns (inspections, deficiencies, baseline_utc, notes). Blank stays unknown."""
    f = case['field']; sid = case['site']['id']; notes = []
    window_start = case['window']['start_utc']
    h = f['history']
    inspections = []
    if h.get('last_completed_local') and h.get('completed_by'):
        when = to_utc(h['last_completed_local'])
        inspections.append({'site_id': sid, 'status': 'COMPLETED', 'completed_at': when, 'inspector': h['completed_by'],
                            'source': FIELD_SOURCES.get(h.get('source', 'user'), h.get('source'))})
        baseline = when
    else:
        baseline = window_start
        notes.append('Inspection history not entered: the routine due date cannot be confirmed. '
                     'It is shown from the window start only as a placeholder.')
    deficiencies = []
    issue_controls = [c for c, v in f['controls'].items() if v in ('needs_maintenance', 'failed')]
    import re
    # Conservative conflict screen, not a substitute for the inspector's assessment.
    note_text=f.get('observation_note','').lower()
    discharge_hint=bool(re.search(r'\b(discharge|off[- ]site|beyond (?:the )?site boundary|(?:into|entering) (?:a |the )?(?:stream|river|storm drain|creek))\b', note_text))
    discharge = f.get('possible_discharge') == 'yes' or discharge_hint
    if discharge_hint and f.get('possible_discharge')=='no':
        notes.append('Field note mentions possible discharge or off-site flow despite No selection: inspector must reconcile.')
    # A recorded problem with no explicit discharge assessment cannot be cleared.
    unresolved = f.get('possible_discharge') != 'no' or discharge_hint
    if len(issue_controls)>1:
        notes.append('Multiple affected controls: enter separate field cases so each classification and deadline can be reviewed.')
    if issue_controls or discharge or (note_text and any(v==NOT_RECORDED for v in f['controls'].values())) or f.get('deficiency_kind') not in (None, NOT_RECORDED):
        when = to_utc(f.get('inspection_start_local'))
        if when and dt(when)>dt(case['window']['as_of_utc']):
            notes.append('Field problem discovery is after the replay clock; no deadline can be assigned yet.')
        if not when:
            notes.append('A field problem was recorded without an inspection time, so no corrective deadline can be computed.')
        else:
            parts = [f"{CONTROL_LABELS.get(c, c)}: {CONDITIONS[f['controls'][c]].lower()}" for c in issue_controls]
            note = (f.get('observation_note') or '').strip() or ('; '.join(parts) if parts else 'Field problem recorded')
            kind = f.get('deficiency_kind')
            deficiencies.append({'id': 'F01', 'site_id': sid, 'discovered_at': when,
                                 'kind': None if kind in (None, NOT_RECORDED) else kind,
                                 'domain_confirmed': bool(f.get('classification_confirmed')) and len(issue_controls)==1,
                                 'possible_discharge': unresolved, 'note': note,
                                 'source': FIELD_SOURCES.get(f.get('source'), f.get('source'))})
    return inspections, deficiencies, baseline, notes


def swppp_for(site_id, controls):
    tmpl = [c for c in json.loads((ROOT / 'data/swppp.json').read_text()) if c['site_id'] == 'S01']
    out = []
    for c in tmpl:
        if c['control'] in controls:
            out.append(dict(c, id=c['id'].replace('S01', site_id), site_id=site_id,
                            text=c['text'], source='Synthetic teaching SWPPP clause (teaching-v1), not the project SWPPP'))
    return out


def station_rows(case, station_id):
    syn = (case.get('weather') or {}).get('synthetic')
    if syn and syn['station_id'] == station_id:
        return syn['rows'], syn['meta']
    return stations.rain_rows(station_id, dt(case['window']['start_utc']), dt(case['window']['as_of_utc']),
                              prefer_live=case['weather'].get('prefer_live', False))


def candidates(case, policy):
    syn = (case.get('weather') or {}).get('synthetic')
    synthetic = {syn['station_id']: (syn['rows'], syn['meta'])} if syn else {}
    return stations.find_candidates(case['site']['lat'], case['site']['lon'], dt(case['window']['start_utc']),
                                    dt(case['window']['as_of_utc']), policy, case['weather'].get('prefer_live', False),
                                    case['station'].get('confirmations'), synthetic)


def engine_inputs(case, policy):
    """Everything the deterministic tools need, sealed into the run folder."""
    if not case.get('window'): raise ValueError('Generate a practice case or set the rain window first.')
    site = case['site']; sel = case['station'].get('selected')
    cands, net_meta = candidates(case, policy)
    chosen = next((c for c in cands if sel and c['id'] == sel), None)
    if chosen is not None:
        rows, rain_meta = station_rows(case, chosen['id'])
        conf = case['station']['confirmations'].get(chosen['id'])
        station = {'id': chosen['id'], 'name': chosen['name'], 'lat': chosen['lat'], 'lon': chosen['lon'],
                   'source': rain_meta.get('label', ''),
                   'approved_by': (f"{conf['by']} (confirmed in app {conf['utc']})" if conf and chosen['qualifies'] else '')}
    else:
        rows, rain_meta = [], {'kind': 'none', 'label': 'No qualifying station selected'}
        station = {'id': 'NONE', 'name': 'No qualifying station', 'lat': site['lat'], 'lon': site['lon'],
                   'source': 'none', 'approved_by': ''}
    inspections, deficiencies, baseline, notes = field_to_records(case)
    f = case['field']
    # Extend history only with a genuine recorded completed inspection. Station selection remains based on the displayed window; missing earlier hours are flagged.
    evaluation_start=dt(case['window']['start_utc']).replace(minute=0,second=0,microsecond=0)
    if inspections:
        last=dt(inspections[-1]['completed_at']).replace(minute=0,second=0,microsecond=0)
        if last<=dt(case['window']['as_of_utc']):
            evaluation_start=min(evaluation_start,last)
        else: notes.append('Last completed inspection is after evaluation time; history requires review.')
    # Bound retrieval to 30 days; older history is explicitly unresolved.
    earliest=dt(case['window']['as_of_utc']).replace(minute=0,second=0,microsecond=0)-timedelta(days=30)
    if evaluation_start<earliest:
        evaluation_start=earliest;notes.append('Inspection history exceeds 30-day retrieval limit; older storm obligations need review.')
    if chosen and not (case.get('weather') or {}).get('synthetic') and evaluation_start<dt(case['window']['start_utc']):
        rows,rain_meta=stations.rain_rows(chosen['id'],evaluation_start,dt(case['window']['as_of_utc']),prefer_live=case['weather'].get('prefer_live',False))
    eng_site = {'id': site['id'], 'name': site['name'], 'lat': site['lat'], 'lon': site['lon'], 'timezone': TZ,
                'schedule': f['schedule'], 'baseline_inspection': baseline, 'swppp_version': 'teaching-v1',
                'inspector': f.get('inspector_of_record') or 'Not recorded (inspector of record to be named)',
                'controls': site['controls'], 'workdays': [0, 1, 2, 3, 4], 'open': '07:00', 'close': '17:00',
                'holidays': [], 'station': station}
    data = {'sites': [eng_site], 'swppp': swppp_for(site['id'], site['controls']), 'deficiencies': deficiencies,
            'inspections': inspections, 'policy': policy, 'rain': rows}
    meta = {'candidates': cands, 'network': net_meta, 'rain_source': rain_meta, 'field_notes': notes,
            'selected_station': chosen,'evaluation_start_utc':stamp(evaluation_start)}
    return data, meta


# ------------------------------------------------------------------ storage
def case_id(case):
    body = json.dumps({k: case[k] for k in ('location_key', 'site', 'window', 'field', 'preset', 'station')},
                      sort_keys=True, default=str)
    tag = (case.get('preset') or {}).get('key', 'manual')
    return f"{case['location_key']}-{tag}-{hashlib.sha256(body.encode()).hexdigest()[:8]}"


def save_case(case, folder=None):
    folder = Path(folder or CASES); folder.mkdir(parents=True, exist_ok=True)
    case = copy.deepcopy(case); case['case_id'] = case_id(case)
    case['saved_utc'] = stamp(datetime.now(timezone.utc).replace(microsecond=0))
    (folder / (case['case_id'] + '.json')).write_text(json.dumps(case, indent=2))
    return case


def load_case(path):
    return json.loads(Path(path).read_text())


def validate_form_dates(field, assessment):
    """Reject inconsistent user input before the form is saved. Engine checks still apply."""
    errors=[]
    visit=field.get('inspection_start_local')
    history=field.get('history',{}).get('last_completed_local')
    if history and dt(to_utc(history)) > assessment:
        errors.append('Last completed inspection cannot be after the assessment time.')
    if history and visit and dt(to_utc(history)) > dt(to_utc(visit)):
        errors.append('Last completed inspection cannot be after the current field visit.')
    if visit and dt(to_utc(visit)) > assessment:
        errors.append('Field visit cannot be after the assessment time.')
    return errors
