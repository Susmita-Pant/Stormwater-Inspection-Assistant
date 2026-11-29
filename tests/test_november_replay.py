"""Regression checks for the real November scenario; not independent field validation."""
import csv, hashlib, json, tempfile, unittest
from pathlib import Path
import agent, engine, locations, practice, replay, stations
ROOT=Path(__file__).resolve().parents[1]
START=engine.dt('2026-11-16T07:00:00Z')
END=engine.dt('2026-11-23T07:00:00Z')

class NovemberReplay(unittest.TestCase):
    def setUp(self): self.data=engine.load(ROOT)
    def test_real_source_hash_and_exact_hourly_conversion(self):
        src=ROOT/'sources/november_hourly.csv'
        meta=json.loads((ROOT/'sources/november_hourly.meta.json').read_text())
        self.assertEqual(hashlib.sha256(src.read_bytes()).hexdigest(),meta['sha256'])
        from make_data import iem_to_rows
        with src.open(newline='',encoding='utf-8') as f: expected=iem_to_rows(csv.DictReader(f))
        self.assertEqual(len(expected),3055)
        self.assertEqual(expected,self.data['rain'])
    def test_storm_crossing_and_missing_hour(self):
        ev={s['id']:engine.rain_check(s,self.data['rain'],END,START,self.data['policy']) for s in self.data['sites']}
        self.assertEqual([k for k,v in ev.items() if v['events']],['S01'])
        e=ev['S01']['events'][0]
        self.assertEqual(e['rain_24h_in'],'0.30')
        self.assertEqual(e['detected_at'],'2026-11-18T06:00:00+00:00')
        self.assertEqual(e['due_utc'],'2026-11-19T05:00:00+00:00')
        self.assertEqual([(k,i) for k,v in ev.items() for i in v['issues'] if i.startswith('Missing hourly')],[('S03','Missing hourly rain interval ending 2026-11-19T05:00:00+00:00')])
    def test_batch_attention_and_audit(self):
        with tempfile.TemporaryDirectory() as t:
            reports,folder=agent.run(out=Path(t)/'run')
            self.assertEqual([r['attention']['level'] for r in reports],['URGENT','ACTION','URGENT','NORMAL','NORMAL','NORMAL'])
            self.assertEqual(sum(d['state']=='OVERDUE' for r in reports for d in r['due_list']),1)
            self.assertTrue(all(r['inspection_status']=='NOT_COMPLETED' for r in reports))
            self.assertEqual(replay.verify(folder)['deterministic_tools_replayed'],24)
    def test_individual_reason_severity(self):
        r=json.loads((ROOT/'outputs/six_demo/reports.json').read_text())[0]
        self.assertEqual(r['attention']['level'],'URGENT')
        self.assertEqual({i['level'] for i in r['attention']['items']},{'REVIEW','URGENT','ACTION'})
    def test_real_november_practice_and_cache(self):
        site=locations.resolve_worksite('ABQ',locations.worksite_options('ABQ')[0][0])
        for preset in practice.PRESETS:
            c=practice.apply_preset(practice.new_case('ABQ',site),preset,self.data['policy'],recent=True)
            self.assertIsNone(c['weather']['synthetic'])
            rows,meta=practice.station_rows(c,'ABQ')
            self.assertEqual(meta['file'],'sources/november_hourly.csv')
            self.assertIn('2026-11',c['window']['as_of_utc'])
            ev=engine.rain_check(practice._stub('ABQ',self.data['policy']),rows,engine.dt(c['window']['as_of_utc']),engine.dt(c['window']['start_utc']),self.data['policy'])
            self.assertEqual(bool(ev['events']),preset!='no_new_rain_trigger')
            self.assertFalse(ev['issues'])
