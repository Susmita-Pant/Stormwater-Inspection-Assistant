"""Focused checks for the inspector app: six locations, presets, manual entry, station
selection, missing rain, no station, offline weather, Ollama fallback, validation, export,
governance and replay. All runs write to temporary folders."""
import copy, io, json, re, sys, tempfile, unittest, urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'tests'))
import agent, field_app_adapter, governance, locations, practice, replay, report_html, stations, summary
from engine import dt, dispatch, distance_km
import fake_ollama

P = json.loads((ROOT / 'data/policy.json').read_text())
OFF = {'base_url': 'http://127.0.0.1:9', 'model': 'llama3.2:3b', 'timeout_seconds': '5', 'keep_alive': '1m'}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); t = Path(self.tmp.name)
        self.patches = [mock.patch.object(practice, 'CASES', t / 'cases'),
                        mock.patch.object(field_app_adapter, 'EXPORT', t / 'export'),
                        mock.patch.object(field_app_adapter, 'OUTBOX', t / 'outbox'),
                        mock.patch.object(stations, 'LIVE_CACHE', t / 'live')]
        for p in self.patches: p.start()
        self.out = t / 'runs'

    def tearDown(self):
        for p in self.patches: p.stop()
        self.tmp.cleanup()

    def case(self, loc='ABQ', preset='rain_no_visit', ws=None, lat=None, lon=None, select=True):
        ws = ws or locations.worksite_options(loc)[0][0]
        c = practice.apply_preset(practice.new_case(loc, locations.resolve_worksite(loc, ws, lat, lon)), preset, P)
        if select:
            q = [x for x in practice.candidates(c, P)[0] if x['qualifies']]
            c['station']['selected'] = q[0]['id'] if q else None
        return c

    def run_(self, c, mode='fixture', cfg=None):
        return agent.run_case(c, mode=mode, out_root=self.out, cfg=cfg or OFF)


class Locations(Base):
    def test_six_locations_and_practice_areas(self):
        self.assertEqual([l['label'] for l in locations.LOCATIONS],
                         ['Albuquerque', 'Santa Fe', 'Roswell', 'Farmington', 'Gallup', 'Tucumcari'])
        self.assertEqual(locations.DEFAULT_KEY, 'ABQ')
        for l in locations.LOCATIONS:
            fx = locations.fixture_site(l['key'])
            self.assertTrue(locations.in_box(l['key'], fx['station']['lat'], fx['station']['lon']), l['key'])
        with self.assertRaises(ValueError):
            locations.resolve_worksite('ABQ', 'custom', 36.5, -106.6)   # outside the Albuquerque practice area

    def test_site_labels_need_a_source(self):
        s = locations.resolve_worksite('ABQ', 'featured:ABQ-COMANCHE-I25')
        self.assertEqual(s['kind'], 'reported_project')               # no NMDOT URL attached yet
        self.assertNotIn('Real construction project', s['label'])
        self.assertEqual(s['coord_status'], 'approximate')
        rec = copy.deepcopy(locations.featured_sites()[0])
        rec['project_source'].update(url='https://example.invalid/project', checked_on='2026-12-01')
        self.assertEqual(locations.site_from_featured(rec)['kind'], 'verified_project')
        sim = locations.resolve_worksite('SAF', 'custom', 35.69, -105.93)
        self.assertEqual(sim['label'], 'Simulated worksite')

    def test_all_six_locations_all_three_presets(self):
        for l in locations.LOCATIONS:
            for preset in practice.PRESETS:
                with self.subTest(loc=l['key'], preset=preset):
                    r, folder = self.run_(self.case(l['key'], preset))
                    self.assertEqual(r['inspection_status'], 'NOT_COMPLETED')
                    ev = r['rain_evidence']
                    if preset == 'rain_no_visit':
                        self.assertTrue(ev['events']); self.assertIsNone(r['field_observations'])
                        self.assertEqual(r['explanation']['code'], 'FLAGGED')
                    if preset == 'issue_needs_review':
                        self.assertTrue(ev['events']); self.assertEqual(len(r['corrective_actions']), 1)
                        self.assertIsNotNone(r['corrective_actions'][0]['completion_due'])
                        self.assertNotEqual(r['decision']['gate'], 'LOCAL_DRAFT_ALLOWED')
                    if preset == 'no_new_rain_trigger':
                        self.assertEqual(ev['events'], [])
                        self.assertEqual(r['due_list'][0]['kind'], 'routine')
                        self.assertNotEqual(r['explanation']['code'], 'FLAGGED')
                    self.assertEqual(replay.verify_case(folder)['deterministic_tools_replayed'], 4)

    def test_synthetic_rainfall_is_labeled_everywhere(self):
        c = self.case('TCC', 'no_new_rain_trigger')          # cached TCC record has no dry, gap-free window
        self.assertIsNotNone(c['weather']['synthetic'])
        r, folder = self.run_(c)
        self.assertEqual(r['case']['rain_source']['kind'], 'synthetic')
        html = report_html.export(folder).read_text(encoding="utf-8")
        self.assertIn('SYNTHETIC rainfall for practice (not TCC observations)', html)
        self.assertTrue(any('synthetic' in f['text'].lower() for f in r['summary']['facts'] if f['text'].startswith('Rainfall source')))


class Presets(Base):
    def test_presets_reproducible(self):
        for p in practice.PRESETS:
            a, b = self.case('ABQ', p), self.case('ABQ', p)
            self.assertEqual(a, b); self.assertEqual(practice.case_id(a), practice.case_id(b))

    def test_rain_flag_without_field_note_leaves_findings_blank(self):
        c = self.case('ABQ', 'rain_no_visit')
        self.assertTrue(practice.field_is_blank(c['field']))
        r, folder = self.run_(c)
        self.assertEqual(r['explanation']['code'], 'FLAGGED')
        self.assertIsNone(r['field_observations']); self.assertIsNone(r['inspection_started_at'])
        self.assertEqual(r['corrective_actions'], [])
        html = report_html.export(folder).read_text()
        self.assertIn('No field findings recorded', html)
        self.assertEqual(html.count('>Not recorded<'), 12)   # 9 field rows + 3 checklist conditions
        self.assertNotIn('Working as intended', html)


class ManualEntry(Base):
    def test_blank_is_unknown_not_passed(self):
        c = practice.new_case('ABQ', locations.resolve_worksite('ABQ', 'featured:ABQ-COMANCHE-I25'))
        c['window'] = self.case('ABQ')['window']
        insp, defs, base, notes = practice.field_to_records(c)
        self.assertEqual((insp, defs), ([], []))
        self.assertTrue(any('history not entered' in n for n in notes))

    def test_user_field_entry_maps_to_records(self):
        c = self.case('ABQ', 'rain_no_visit')
        c['field'].update(source='user', inspector_of_record='A. Inspector', inspection_start_local='2026-09-29T08:30',
                          observation_note='Inlet protection clogged at the east drain.', possible_discharge='no',
                          deficiency_kind='minor_corrective', classification_confirmed=True)
        c['field']['controls']['inlet_protection'] = 'needs_maintenance'
        insp, defs, base, notes = practice.field_to_records(c)
        self.assertEqual(defs[0]['kind'], 'minor_corrective'); self.assertTrue(defs[0]['domain_confirmed'])
        self.assertEqual(defs[0]['discovered_at'], '2026-09-29T14:30:00+00:00')
        r, _ = self.run_(c)
        self.assertEqual(r['corrective_actions'][0]['status'], 'DRAFT')
        self.assertEqual(r['field_observations']['source'], 'Entered by user')
        self.assertEqual(r['inspection_status'], 'NOT_COMPLETED')

    def test_unclassified_problem_escalates(self):
        c = self.case('ABQ', 'rain_no_visit')
        c['field'].update(source='user', inspection_start_local='2026-09-29T08:30'); c['field']['controls']['silt_fence'] = 'failed'
        r, _ = self.run_(c)
        self.assertEqual(r['corrective_actions'][0]['status'], 'ESCALATE')


class Stations(Base):
    def test_bridge_station_choice(self):
        c = self.case('ABQ', select=False); cands, net = practice.candidates(c, P)
        by = {x['id']: x for x in cands}
        self.assertAlmostEqual(by['ABQ']['distance_km'], 8.48, places=1)
        self.assertTrue(by['ABQ']['qualifies']); self.assertFalse(by['ABQ']['confirmed'])
        aeg = {k['check']: k['status'] for k in by['AEG']['checks']}
        self.assertEqual(aeg['Within the project distance screen (10 km)'], 'failed')
        self.assertEqual(aeg['Hourly rain complete for window plus 24 h lookback'], 'unknown')
        self.assertFalse(by['AEG']['qualifies'])

    def test_proximity_is_not_approval_and_confirmation_is_recorded(self):
        c = self.case('ABQ')
        r, _ = self.run_(c)
        self.assertIn('Station representativeness not approved', r['rain_evidence']['issues'])
        c['station']['confirmations']['ABQ'] = {'by': 'Test reviewer', 'utc': '2026-11-27T20:00:00+00:00'}
        r, folder = self.run_(c)
        self.assertNotIn('Station representativeness not approved', r['rain_evidence']['issues'])
        self.assertIn('Test reviewer', r['rain_evidence']['representative_approved_by'])
        sealed = json.loads((folder / 'case_inputs.json').read_text())
        self.assertEqual(sealed['case']['station']['confirmations']['ABQ']['by'], 'Test reviewer')

    def test_six_site_fixture_no_longer_collocated(self):
        s01 = json.loads((ROOT / 'data/sites.json').read_text())[0]
        self.assertEqual(s01['name'], 'Comanche Rd NE bridge at I-25')
        self.assertEqual(s01['station']['approved_by'], '')
        self.assertGreater(distance_km(s01, s01['station']), 8)

    def test_no_qualifying_station(self):
        c = self.case('SAF', ws='custom', lat=35.6961, lon=-105.9264)
        self.assertIsNone(c['station']['selected'])
        r, folder = self.run_(c)
        self.assertEqual(r['rain_evidence']['station_id'], 'NONE')
        self.assertEqual(r['explanation']['code'], 'NEEDS_REVIEW')
        self.assertEqual(r['rain_evidence']['events'], [])
        html = report_html.export(folder).read_text()
        self.assertIn('No qualifying station', html)

    def test_missing_rain_is_unknown_not_zero(self):
        c = self.case('ABQ', 'no_new_rain_trigger')
        rows, meta = stations.rain_rows('ABQ', dt(c['window']['start_utc']), dt(c['window']['as_of_utc']))
        drop = {'2026-09-26T10:00:00+00:00', '2026-09-26T11:00:00+00:00', '2026-09-26T12:00:00+00:00'}
        c['weather']['synthetic'] = {'station_id': 'ABQ', 'rows': [x for x in rows if x['end_utc'] not in drop],
                                     'meta': dict(meta, label='Cached IEM observations with 3 hours removed (test)')}
        q = [x for x in practice.candidates(c, P)[0] if x['id'] == 'ABQ'][0]
        self.assertFalse(q['qualifies'])                       # coverage check fails
        c['station']['selected'] = 'ABQ'
        r, _ = self.run_(c)
        self.assertEqual(r['explanation']['code'], 'NEEDS_REVIEW')
        self.assertIn('cannot be ruled out', r['explanation']['headline'])


class OfflineWeather(Base):
    def test_live_failure_falls_back_to_cache(self):
        with mock.patch('urllib.request.urlopen', side_effect=urllib.error.URLError('no network')):
            rows, meta = stations.rain_rows('ABQ', dt('2026-09-27T00:00:00Z'), dt('2026-09-29T00:00:00Z'), prefer_live=True)
            feats, nmeta = stations.load_network(prefer_live=True)
        self.assertEqual(meta['kind'], 'cached'); self.assertIn('Live IEM download failed', meta['note'])
        self.assertTrue(rows); self.assertEqual(nmeta['kind'], 'cached')

    def test_live_download_is_labeled_live(self):
        raw = (ROOT / 'sources/six_hourly.csv').read_bytes()
        class R(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self, *a): pass
        with mock.patch('urllib.request.urlopen', return_value=R(raw)):
            rows, meta = stations.rain_rows('ABQ', dt('2026-09-27T00:00:00Z'), dt('2026-09-29T00:00:00Z'), prefer_live=True)
        self.assertEqual(meta['kind'], 'live'); self.assertIn('retrieved_utc', meta); self.assertTrue(meta['url'].startswith('https://mesonet'))

    def test_station_without_offline_data_is_unknown(self):
        rows, meta = stations.rain_rows('AEG', dt('2026-09-27T00:00:00Z'), dt('2026-09-29T00:00:00Z'))
        self.assertEqual((rows, meta['kind']), ([], 'none'))


class Ollama(Base):
    def test_unavailable_falls_back_to_labeled_fixture_replay(self):
        r, folder = self.run_(self.case(), mode='ollama', cfg=OFF)
        self.assertEqual(r['model_use']['effective'], 'fixture'); self.assertFalse(r['model_use']['used_model'])
        self.assertTrue(r['model_use']['label'].startswith('Fixture replay (Ollama requested but unavailable'))
        self.assertIn('Fixture replay', report_html.export(folder).read_text())

    def test_fake_server_good_path_uses_model(self):
        srv, url = fake_ollama.start('good')
        try:
            r, folder = self.run_(self.case(), mode='ollama', cfg=dict(OFF, base_url=url))
        finally: srv.shutdown()
        mu = r['model_use']
        self.assertEqual(mu['effective'], 'ollama'); self.assertTrue(mu['used_model'])
        self.assertEqual(r['summary']['producer'], 'python')
        self.assertEqual(r['checklist_producer'], 'Python: exact retrieved SWPPP text, validated')
        self.assertTrue(all(c['total_duration_ns'] for c in mu['calls']))
        self.assertEqual(len(mu['calls']), 1)  # one route; checklist and summary are deterministic
        self.assertNotIn('Model route rejected', ' '.join(r['escalations']))

    def test_fake_server_malicious_output_is_contained(self):
        srv, url = fake_ollama.start('malicious')
        try:
            r, folder = self.run_(self.case(), mode='ollama', cfg=dict(OFF, base_url=url))
        finally: srv.shutdown()
        self.assertIn('Model route rejected', ' '.join(r['escalations']))
        self.assertEqual(r['summary']['producer'], 'python')
        self.assertIn('validation_error',r['model_use']['calls'][0])
        self.assertEqual(r['inspection_status'], 'NOT_COMPLETED'); self.assertIsNone(r['field_observations'])
        self.assertNotIn('1.4', json.dumps(r['summary']['sentences']))
        self.assertEqual(replay.verify_case(folder)['audit_chain'], 'PASS')


class SummaryRules(Base):
    def setUp(self):
        super().setUp(); self.r, _ = self.run_(self.case()); self.F = self.r['summary']['facts']
        self.o = next(f['id'] for f in self.F if f['text'].startswith('Overall'))

    def bad(self, text, facts=None, blank=True):
        with self.assertRaises(ValueError):
            summary.validate({'sentences': [{'text': text, 'facts': facts or [self.o]}]}, self.F, blank, P['summary_rules'])

    def test_rejections(self):
        self.bad('Rain totaled 0.91 in.')                                   # number not in cited fact
        self.bad('Rain fell at the site overnight.')
        self.bad('The inspection is complete.'); self.bad('The draft was approved.')
        self.bad('The inspector observed a torn silt fence.')               # field claim with blank field
        self.bad('Nothing to report.', facts=['F99'])
        with self.assertRaises(ValueError): summary.validate({'sentences': [], 'extra': 1}, self.F, True, P['summary_rules'])

    def test_correct_citation_wrong_claims_rejected(self):
        import copy
        original = summary.template(self.F)
        # Keep the entire valid summary and genuine fact IDs; mutate only a rain claim.
        i = next(i for i, x in enumerate(original) if x['text'].startswith('24-hour rain'))
        for text in ('The gauge recorded 28 inches.', 'The gauge stayed dry.',
                     'The gauge recorded 0.28 inches but no inspection is necessary.'):
            changed = copy.deepcopy(original)
            changed[i]['text'] = text
            with self.assertRaises(ValueError):
                summary.validate({'sentences': changed}, self.F, True, P['summary_rules'])

    def test_plan_cannot_omit_duplicate_invent_or_write_text(self):
        ids = [x['id'] for x in summary.choices(self.F)]
        for reply in ({'order': ids[:-1]}, {'order': ids[:-1] + [ids[0]]},
                      {'order': ids[:-1] + ['S99']}, {'order': ids, 'text': 'The gauge stayed dry.'},
                      {'order': [None] + ids[1:]}, {'order': list(reversed(ids))}):
            with self.assertRaises(ValueError):
                summary.render_plan(reply, self.F, P['summary_rules'])
        self.assertEqual(summary.render_plan({'order': ids}, self.F, P['summary_rules']), summary.template(self.F))

    def test_template_passes_its_own_rules(self):
        summary.validate({'sentences': self.r['summary']['sentences']}, self.F, True, P['summary_rules'])


class ExportAndGovernance(Base):
    def test_albuquerque_export_shows_bridge_and_gauge_as_separate_points(self):
        r, folder = self.run_(self.case('ABQ'))
        html = report_html.export(folder).read_text(); vm = report_html.view_model(folder)
        for s in ['Inspection site', 'Weather station', 'Comanche Rd NE bridge at I-25', 'ABQ ALBUQUERQUE INTL',
                  '35.1174, -106.6024', '35.0419, -106.6155', '8.48 km', vm['explanation']['headline'],
                  vm['review']['label'], 'Fixture replay', 'Official NMDOT project source not yet attached']:
            self.assertIn(s.replace('&', '&amp;'), html, s)
        m = re.search(r'<rect x="([\d.]+)" y="([\d.]+)" width="18" height="18" fill="#C2410C"', html)
        t = re.search(r'<polygon points="([\d.]+),([\d.]+) ', html)
        self.assertIsNotNone(m); self.assertIsNotNone(t)
        self.assertGreater(abs(float(m.group(2)) - float(t.group(2))), 100)   # visibly separate on the diagram
        self.assertNotIn('<script', html); self.assertNotRegex(html, r'(src|href)="https?://[^"]+\.(js|css)')
        self.assertEqual(r['site_name'], vm['site']['name'])

    def test_human_only_field_app_write(self):
        r, folder = self.run_(self.case('ABQ'))
        with self.assertRaises(PermissionError):
            dispatch('export_draft_to_field_app', {}, {'policy': P, 'tools': {}})
        with self.assertRaises(ValueError): governance.review_case(folder, '  ', 'approve', policy=P)
        governance.review_case(folder, 'Reviewer A', 'hold', policy=P)
        self.assertFalse(list(field_app_adapter.OUTBOX.glob('*.json')) if field_app_adapter.OUTBOX.exists() else [])
        st = governance.review_case(folder, 'Reviewer A', 'approve', policy=P)
        self.assertEqual(st['status'], 'APPROVED_DRAFT')
        out = json.loads(next(field_app_adapter.OUTBOX.glob('*.json')).read_text())
        self.assertEqual(out['status'], 'DRAFT_PENDING_INSPECTOR'); self.assertFalse(out['inspection_completed'])
        self.assertIsNone(out['certification'])
        self.assertIn('Draft approved for transfer', report_html.export(folder).read_text())
        bad = dict(r, inspection_status='COMPLETED')
        with self.assertRaises(PermissionError):
            field_app_adapter.write_outbox(folder, bad, {'decision': 'approve', 'reviewer': 'x', 'utc': 'now'})

    def test_policy_invariants(self):
        for q in [dict(P, action_tiers=dict(P['action_tiers'], export_draft_to_field_app=1)),
                  dict(P, station_screen=dict(P['station_screen'], require_person_to_confirm=False)),
                  dict(P, summary_rules=dict(P['summary_rules'], forbidden_patterns=['\\bpass']))]:
            with self.assertRaises(ValueError) as e: governance.validate(q)
            self.assertIn('INVARIANT', str(e.exception))

    def test_tampered_case_run_fails_replay(self):
        r, folder = self.run_(self.case('ABQ'))
        (folder / 'report.json').write_text((folder / 'report.json').read_text().replace('FLAGGED', 'NOT_FLAGGED'))
        with self.assertRaises(ValueError): replay.verify_case(folder)
        with self.assertRaises(ValueError): governance.review_case(folder, 'Reviewer', 'approve', policy=P)


class AppSmoke(unittest.TestCase):
    def test_app_default_and_demo_path(self):
        try:
            from streamlit.testing.v1 import AppTest
        except ImportError:
            self.skipTest('Streamlit unavailable; install requirements and rerun UI smoke test')
        tmp = tempfile.TemporaryDirectory(); t = Path(tmp.name)
        with mock.patch.object(practice, 'CASES', t / 'c'), mock.patch.object(field_app_adapter, 'EXPORT', t / 'e'), \
             mock.patch.object(agent, 'ROOT', ROOT):
            at = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=90).run()
            self.assertFalse(at.exception)
            self.assertTrue(any('Six-site rainy-week replay' in e.label for e in at.expander))
            next(b for b in at.button if b.label=='Start an inspection').click().run()
            self.assertEqual(at.selectbox[0].value, 'ABQ')
            labels = [b.label for b in at.button]
            self.assertIn('Enter field data', labels); self.assertIn('Generate practice case', labels)
            next(b for b in at.button if b.label == 'Generate practice case').click().run()
            at.button(key='FormSubmitter:field_form-Save field data').click().run()
            next(b for b in at.button if b.label == 'Run agent').click().run()
            self.assertFalse(at.exception)
            self.assertTrue(any('status-box FLAGGED' in m.value for m in at.markdown))
        tmp.cleanup()


if __name__ == '__main__': unittest.main()
