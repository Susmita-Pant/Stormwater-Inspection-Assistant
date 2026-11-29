"""Build offline project inputs from frozen IEM data and synthetic records.

Change in this version: S01 (Albuquerque) is no longer a simulated works placed at the
airport. Its worksite is the Comanche Rd NE bridge at I-25 (sources/featured_sites.json)
and the ABQ airport gauge is a separate weather station about 8.5 km away. Station
representativeness for S01 is left unapproved, so the agent routes it to a person.
S02-S06 keep the earlier teaching assumption (simulated works at the airport point),
recorded as a classroom assumption, not as a human approval.
"""
import csv, json
from datetime import datetime, timedelta, timezone
from pathlib import Path
R = Path(__file__).resolve().parent
CODES = ['ABQ', 'SAF', 'ROW', 'FMN', 'GUP', 'TCC']
FEATURED = {'ABQ': 'ABQ-COMANCHE-I25'}


def iem_to_rows(reader):
    """IEM hourlyprecip 'valid' is the start of the hour in which precipitation fell.
    0.0001 is IEM's trace marker; it is kept as 0 with quality 'trace'."""
    out = []
    for r in reader:
        t = datetime.fromisoformat(r['valid']).replace(tzinfo=timezone.utc)
        v = r['precip_in']
        out.append({'station_id': r['station'], 'start_utc': t.isoformat(), 'end_utc': (t + timedelta(hours=1)).isoformat(),
                    'rain_in': '0' if v == '0.0001' else v, 'units': 'in', 'quality': 'trace' if v == '0.0001' else 'ok'})
    return out


def september_main():
    data = R / 'data'
    def write(k, obj): (data / (k + '.json')).write_text(json.dumps(obj, indent=2))
    def original(k): return json.loads((R / 'fixtures/data' / (k + '.json')).read_text())
    meta = {f['id']: f for f in json.loads((R / 'sources/NM_ASOS.geojson').read_text())['features']}
    featured = {s['id']: s for s in json.loads((R / 'sources/featured_sites.json').read_text())['sites']}
    sites = []; plans = []
    for i, code in enumerate(CODES):
        station = meta[code]; lon, lat = station['geometry']['coordinates']
        s = original('sites')[i % 3]; old = s['id']; sid = f'S{i+1:02d}'
        st = dict(id=code, name=station['properties']['sname'], lat=lat, lon=lon,
                  source='IEM NM_ASOS processed hourly precipitation')
        if code in FEATURED:
            f = featured[FEATURED[code]]
            s.update(id=sid, name=f['name'], lat=f['coordinates']['lat'], lon=f['coordinates']['lon'],
                     inspector='Fictional inspector ' + sid, site_kind='reported_project',
                     site_note='Coordinates approximate; official NMDOT source must be attached (sources/featured_sites.json).')
            st['approved_by'] = ''   # not collocated any more: a person must confirm representativeness
        else:
            s.update(id=sid, name=station['properties']['sname'] + ' | simulated works', lat=lat, lon=lon,
                     inspector='Fictional inspector ' + sid, site_kind='simulated',
                     site_note='Simulated works placed at the airport station coordinates.')
            st['approved_by'] = 'Classroom assumption: simulated works placed at the station point (not a human approval)'
        s['station'] = st
        sites.append(s)
        for c in original('swppp'):
            if c['site_id'] == old:
                c.update(id=c['id'].replace(old, sid), site_id=sid); plans.append(c)
    write('sites', sites); write('swppp', plans)
    for k in ['deficiencies', 'inspections']: write(k, original(k))
    with (data / 'rain.csv').open('w', newline='') as out, (R / 'sources/six_hourly.csv').open() as src:
        w = csv.writer(out); w.writerow(['station_id', 'start_utc', 'end_utc', 'rain_in', 'units', 'quality'])
        for r in iem_to_rows(csv.DictReader(src)):
            w.writerow([r[k] for k in ['station_id', 'start_utc', 'end_utc', 'rain_in', 'units', 'quality']])


def main():
    """Build November teaching scenario with untouched real IEM hourly data."""
    data=R/'data'; old=R/'archive/september/data'
    def read(k): return json.loads((old/(k+'.json')).read_text(encoding='utf-8'))
    def write(k,v): (data/(k+'.json')).write_text(json.dumps(v,indent=2),encoding='utf-8')
    sites=read('sites')
    # Synthetic pre-replay history: earlier obligations are assumed addressed by
    # the Nov 15 visit (17:00 MST); ABQ has no post-storm completion. Weekly
    # site visits are seeded on Nov 16. No real inspection is claimed.
    for s in sites:
        s['baseline_inspection']='2026-11-16T17:00:00+00:00' if s['schedule']=='weekly' else '2026-11-16T00:00:00+00:00'
    write('sites',sites);write('swppp',read('swppp'));write('policy',read('policy'))
    write('inspections',[{'site_id':'S02','status':'COMPLETED','completed_at':'2026-11-20T17:00:00+00:00','inspector':'Synthetic inspector S02','source':'synthetic teaching record'}])
    defs=read('deficiencies')
    for d in defs:
        d['discovered_at']='2026-11-22T18:00:00+00:00'
        d['source']='synthetic teaching record; not actual site finding'
    write('deficiencies',defs)
    fields=['station_id','start_utc','end_utc','rain_in','units','quality']
    with (data/'rain.csv').open('w',newline='',encoding='utf-8') as f, (R/'sources/november_hourly.csv').open(newline='',encoding='utf-8') as src:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for row in iem_to_rows(csv.DictReader(src)):
            w.writerow(row)

if __name__ == '__main__': main()
