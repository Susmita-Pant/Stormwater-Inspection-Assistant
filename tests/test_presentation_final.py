import json, unittest
from pathlib import Path
from test_inspector_app import Base, P
import practice, locations, presentation as ui, report_html, replay
from engine import dt
ROOT=Path(__file__).resolve().parents[1]

class PresentationFinal(Base):
    def test_future_history_rejected_before_save(self):
        f=practice.blank_field(['silt_fence'])
        f['inspection_start_local']='2026-11-18T08:00'
        f['history']['last_completed_local']='2026-11-30T08:00'
        self.assertTrue(practice.validate_form_dates(f,dt('2026-11-18T17:00:00Z')))
        f['history']['last_completed_local']='2026-11-16T08:00'
        self.assertEqual(practice.validate_form_dates(f,dt('2026-11-18T17:00:00Z')),[])
    def test_daytime_november_visit_and_next_action(self):
        site=locations.resolve_worksite('ABQ',locations.worksite_options('ABQ')[0][0]); c=practice.apply_preset(practice.new_case('ABQ',site),'issue_needs_review',P,recent=True)
        self.assertEqual(c['field']['inspection_start_local'],'2026-11-18T08:00')
        c['station']['selected']='ABQ'; c['station']['confirmations']['ABQ']={'by':practice.PRACTICE_INSPECTOR,'utc':'2026-11-18T17:00:00+00:00'}
        r,folder=self.run_(c)
        self.assertEqual(r['status'],'DRAFT')
        self.assertTrue(any('Field visit recorded before the deadline' in a for a in r['explanation']['actions']))
        self.assertEqual(r['inspection_status'],'NOT_COMPLETED')
        self.assertEqual(r['corrective_actions'][0]['completion_due'],'2026-11-25T15:00:00+00:00')
        h=report_html.export(folder).read_text(encoding='utf-8')
        for text in ('No exceptional escalation identified','Mandatory review','Completion not verified','EPA CGP 5.4.1a','Field visit recorded before the deadline'):
            self.assertIn(text,h)
        self.assertNotIn('OPEN_AS_OF_REPLAY',h)
        self.assertEqual(replay.verify_case(folder)['audit_chain'],'PASS')
    def test_dashboard_labels_and_local_time(self):
        reports=json.loads((ROOT/'outputs/six_demo/reports.json').read_text())
        self.assertIn('Silt fence collapsed',ui.reason(reports[0],'Open corrective action D01; inspector must verify completion'))
        self.assertIn('MST',ui.local_text('2026-11-19T05:00:00+00:00'))
    def test_escalation_is_visible(self):
        c=self.case('ABQ','issue_needs_review');c['field']['possible_discharge']='yes'
        r,folder=self.run_(c);self.assertEqual(r['status'],'ESCALATE')
        h=report_html.export(folder).read_text(encoding='utf-8')
        self.assertIn('Exceptional review required',h);self.assertIn('Possible discharge',h)
        self.assertNotIn('No exceptional escalation identified',h)
