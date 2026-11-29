"""Find nearby rain gauges for a worksite and explain which ones can be used.

Data provider: Iowa Environmental Mesonet (IEM), the same provider the project already
uses. Two IEM services:
  station list   https://mesonet.agron.iastate.edu/geojson/network/NM_ASOS.geojson
  hourly precip  https://mesonet.agron.iastate.edu/cgi-bin/request/hourlyprecip.py
Both have cached copies in sources/ so the classroom demo runs offline.

Every candidate gets a list of checks. Each check is 'met', 'failed', 'unknown' or
'pending' (waiting for a person), with the rule it comes from. A station qualifies only
when every automatic check is met. Qualifying is not approval: a named person confirms
that the gauge represents the site, and the app records who and when.
"""
import csv, hashlib, io, json, math, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from engine import distance_km, dt, stamp
from make_data import iem_to_rows

ROOT = Path(__file__).resolve().parent
SRC = ROOT / 'sources'
NETWORK_URL = 'https://mesonet.agron.iastate.edu/geojson/network/NM_ASOS.geojson'
PRECIP_URL = ('https://mesonet.agron.iastate.edu/cgi-bin/request/hourlyprecip.py?network=NM_ASOS&station={sid}'
              '&sts={sts}&ets={ets}&tz=UTC&lalo=1')
CACHE_META = SRC / 'six_hourly.meta.json'
LIVE_CACHE = SRC / 'live_cache'


def _sha(b): return hashlib.sha256(b).hexdigest()


def _now(): return datetime.now(timezone.utc).replace(microsecond=0)


# ------------------------------------------------------------------ station network
def load_network(prefer_live=False, timeout=6):
    """Return (features, meta). meta says where the station list came from."""
    if prefer_live:
        try:
            with urllib.request.urlopen(NETWORK_URL, timeout=timeout) as r:
                raw = r.read()
            feats = json.loads(raw)['features']
            return feats, {'kind': 'live', 'label': 'IEM station list, downloaded now', 'url': NETWORK_URL,
                           'retrieved_utc': stamp(_now()), 'sha256': _sha(raw)}
        except (urllib.error.URLError, OSError, ValueError, KeyError) as e:
            fallback_reason = f'Live station list unavailable ({getattr(e, "reason", e)}); using cached copy.'
        else:
            fallback_reason = None
    else:
        fallback_reason = None
    p = SRC / 'NM_ASOS.geojson'; raw = p.read_bytes()
    meta = {'kind': 'cached', 'label': 'IEM station list, cached copy in sources/NM_ASOS.geojson', 'url': NETWORK_URL,
            'retrieved_utc': json.loads(CACHE_META.read_text())['station_list_retrieved'] if CACHE_META.exists() else 'not recorded',
            'sha256': _sha(raw), 'file': 'sources/NM_ASOS.geojson'}
    if fallback_reason: meta['note'] = fallback_reason
    return json.loads(raw)['features'], meta


def nearby(lat, lon, features, radius_km, limit):
    site = {'lat': lat, 'lon': lon}; out = []
    for f in features:
        slon, slat = f['geometry']['coordinates']
        d = distance_km(site, {'lat': slat, 'lon': slon})
        if d <= radius_km:
            p = f['properties']
            out.append({'id': f['id'], 'name': p.get('sname', f['id']), 'lat': slat, 'lon': slon, 'distance_km': d,
                        'network': p.get('network', 'NM_ASOS'), 'archive_begin': p.get('archive_begin'),
                        'archive_end': p.get('archive_end'), 'online': p.get('online'),
                        'has_phour': (p.get('attributes') or {}).get('HAS_PHOUR')})
    out.sort(key=lambda c: (c['distance_km'], c['id']))
    return out[:limit]


# ------------------------------------------------------------------ hourly precipitation
def cached_snapshot_meta():
    m = json.loads(CACHE_META.read_text()) if CACHE_META.exists() else {}
    return m


def _cached_rows(station_id, start=None, as_of=None):
    # Keep the two real downloads separate; never combine overlapping gauge observations.
    recent = SRC / 'november_hourly.csv'
    if recent.exists() and start is not None and as_of is not None and as_of >= dt('2026-11-06T07:00:00Z') and start < dt('2026-11-28T07:00:00Z'):
        with recent.open(newline='',encoding='utf-8') as f:
            rows=[r for r in iem_to_rows(csv.DictReader(f)) if r['station_id']==station_id]
        if rows:
            m=json.loads((SRC/'november_hourly.meta.json').read_text(encoding='utf-8'))
            return rows, {'kind':'cached','label':'Cached real November IEM observations','file':'sources/november_hourly.csv','url':m['url'],'retrieved_utc':m['retrieved'],'observations_utc':m['observations_utc'],'sha256':m['sha256']}

    with (SRC / 'six_hourly.csv').open(newline='') as f:
        rows = [r for r in iem_to_rows(csv.DictReader(f)) if r['station_id'] == station_id]
    if rows:
        m = cached_snapshot_meta()
        return rows, {'kind': 'cached', 'label': 'Cached historical IEM observations (offline snapshot)',
                      'file': 'sources/six_hourly.csv', 'url': m.get('url'), 'retrieved_utc': m.get('retrieved'),
                      'observations_utc': m.get('observations_utc'), 'sha256': m.get('sha256')}
    for meta_path in sorted(LIVE_CACHE.glob(f'{station_id}_*.json')):
        meta = json.loads(meta_path.read_text())
        with (LIVE_CACHE / meta['file']).open(newline='') as f:
            rows = iem_to_rows(csv.DictReader(f))
        meta = dict(meta, kind='cached', label='Earlier live IEM download, cached on this computer')
        return rows, meta
    return [], None


def _live_rows(station_id, start, as_of, timeout=8):
    sts = (start - timedelta(hours=24)).strftime('%Y-%m-%dT%H:%MZ')
    ets = (as_of + timedelta(hours=1)).strftime('%Y-%m-%dT%H:%MZ')
    url = PRECIP_URL.format(sid=station_id, sts=sts, ets=ets)
    with urllib.request.urlopen(url, timeout=timeout) as r:
        raw = r.read()
    text = raw.decode('utf-8')
    rows = iem_to_rows(csv.DictReader(io.StringIO(text)))
    LIVE_CACHE.mkdir(parents=True, exist_ok=True)
    stem = f"{station_id}_{sts.replace(':', '')}_{ets.replace(':', '')}"
    (LIVE_CACHE / (stem + '.csv')).write_bytes(raw)
    meta = {'kind': 'live', 'label': 'Live IEM download (historical or recent observations)', 'url': url,
            'retrieved_utc': stamp(_now()), 'sha256': _sha(raw), 'file': stem + '.csv',
            'observations_utc': f'{sts} to {ets}'}
    (LIVE_CACHE / (stem + '.json')).write_text(json.dumps(meta, indent=2))
    return rows, meta


def rain_rows(station_id, start, as_of, prefer_live=False):
    """Hourly rows for a station plus a provenance block. Never invents data: if nothing is
    available the rows are empty and the provenance says so."""
    note = None
    if prefer_live:
        try:
            rows, meta = _live_rows(station_id, start, as_of)
            return rows, meta
        except (urllib.error.URLError, OSError, ValueError) as e:
            note = f'Live IEM download failed ({getattr(e, "reason", e)}). Showing cached data if available.'
    rows, meta = _cached_rows(station_id, start, as_of)
    if meta is None:
        meta = {'kind': 'none', 'label': 'No rainfall data available offline for this station',
                'url': PRECIP_URL.format(sid=station_id, sts='...', ets='...')}
    if note: meta = dict(meta, note=note)
    return rows, meta


def coverage(station_id, rows, start, as_of):
    """Count hourly intervals needed for the rain rule (window plus 24 h lookback)."""
    have = {dt(r['end_utc']) for r in rows if r['station_id'] == station_id}
    t = start - timedelta(hours=23); need = 0; got = 0; missing = []
    while t <= as_of:
        need += 1
        if t in have: got += 1
        else: missing.append(stamp(t))
        t += timedelta(hours=1)
    last = max((x for x in have if x <= as_of), default=None)
    return {'needed': need, 'present': got, 'missing': missing, 'last_observation': stamp(last) if last else None}


# ------------------------------------------------------------------ checks
def evaluate(cand, rows, rain_meta, start, as_of, policy, confirmation=None):
    """Checks for one candidate. Basis says whether a rule is written (brief/permit) or a
    configurable classroom assumption from data/policy.json."""
    src = policy['requirement_sources']; screen = policy['station_screen']; checks = []

    def add(name, status, detail, basis, automatic=True):
        checks.append({'check': name, 'status': status, 'detail': detail, 'basis': basis, 'automatic': automatic})

    add('Distance from worksite is stated', 'met', f"{cand['distance_km']:.2f} km (great-circle)", src['state_station_and_distance'])
    hp = cand.get('has_phour')
    add('Station reports hourly precipitation', 'met' if hp == '1' else 'failed' if hp == '0' else 'unknown',
        {'1': 'IEM metadata HAS_PHOUR = 1', '0': 'IEM metadata HAS_PHOUR = 0'}.get(hp, 'IEM metadata does not say'),
        'Project rule: the rain check needs hourly increments')
    ab, ae = cand.get('archive_begin'), cand.get('archive_end')
    if ab is None: st, det = 'unknown', 'Archive dates not in metadata'
    else:
        ok = ab <= stamp(start)[:10] and (ae is None or ae >= stamp(as_of)[:10])
        st, det = ('met' if ok else 'failed'), f"Archive {ab} to {ae or 'present'}"
    add('Station was operating during the window', st, det, 'Project rule: data must exist for the window')
    within = cand['distance_km'] <= policy['max_station_km']
    add(f"Within the project distance screen ({policy['max_station_km']} km)", 'met' if within else 'failed',
        f"{cand['distance_km']:.2f} km vs {policy['max_station_km']} km", src['max_station_km'])
    if rain_meta is None or rain_meta.get('kind') == 'none' or not rows:
        add('Hourly rain complete for window plus 24 h lookback', 'unknown',
            'No rainfall data available offline for this station. Try live download.', src['require_full_coverage'])
        add(f"Latest observation within {policy['max_age_hours']} h of evaluation time", 'unknown', 'No data', src['max_age_hours'])
    else:
        cov = coverage(cand['id'], rows, start, as_of)
        full = cov['present'] == cov['needed']
        add('Hourly rain complete for window plus 24 h lookback', 'met' if full else 'failed',
            f"{cov['present']} of {cov['needed']} hours present" + ('' if full else f"; first missing hour ends {cov['missing'][0]}"),
            src['require_full_coverage'])
        last = cov['last_observation']
        fresh = last is not None and (as_of - dt(last)).total_seconds() <= policy['max_age_hours'] * 3600
        add(f"Latest observation within {policy['max_age_hours']} h of evaluation time", 'met' if fresh else 'failed',
            f"Last hour ends {last}" if last else 'No observation before evaluation time', src['max_age_hours'])
    if confirmation:
        add('Representativeness confirmed by a person', 'met',
            f"Confirmed by {confirmation['by']} at {confirmation['utc']}", src['require_person_to_confirm'], automatic=False)
    else:
        add('Representativeness confirmed by a person', 'pending', 'Not yet confirmed. Proximity alone is not approval.',
            src['require_person_to_confirm'], automatic=False)
    auto = [c for c in checks if c['automatic']]
    qualifies = all(c['status'] == 'met' for c in auto)
    failed = [c['check'] for c in auto if c['status'] == 'failed']
    unknown = [c['check'] for c in auto if c['status'] == 'unknown']
    if qualifies and confirmation: verdict = 'Qualifies and confirmed for this case'
    elif qualifies: verdict = 'Qualifies; waiting for a person to confirm'
    elif failed: verdict = 'Does not qualify: ' + '; '.join(failed)
    else: verdict = 'Cannot confirm: ' + '; '.join(unknown)
    return {**cand, 'checks': checks, 'qualifies': qualifies, 'confirmed': bool(confirmation and qualifies),
            'verdict': verdict, 'rain_source': rain_meta}


def find_candidates(lat, lon, start, as_of, policy, prefer_live=False, confirmations=None, synthetic=None):
    """Candidates sorted by distance, each with checks. `synthetic` maps station id to
    (rows, meta) for preset synthetic rainfall, which is labeled as synthetic."""
    feats, net_meta = load_network(prefer_live)
    sc = policy['station_screen']; confirmations = confirmations or {}; synthetic = synthetic or {}
    out = []
    for c in nearby(lat, lon, feats, sc['search_radius_km'], sc['max_candidates']):
        if c['id'] in synthetic: rows, meta = synthetic[c['id']]
        else: rows, meta = rain_rows(c['id'], start, as_of, prefer_live)
        out.append(evaluate(c, rows, meta, start, as_of, policy, confirmations.get(c['id'])))
    return out, net_meta


def suggestion(cands):
    """First qualifying candidate by distance, offered for review only (never auto-approved)."""
    return next((c for c in cands if c['qualifies']), None)


def network_reachable(timeout=3):
    try:
        with urllib.request.urlopen(NETWORK_URL, timeout=timeout) as r:
            r.read(64)
        return True, None
    except (urllib.error.URLError, OSError) as e:
        return False, str(getattr(e, 'reason', e))
