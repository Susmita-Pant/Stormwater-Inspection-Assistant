import json
from unittest import mock
from test_inspector_app import Base, OFF, P, fake_ollama
import action_review, corrective_assist, governance, field_app_adapter, report_html, replay
from engine import dispatch

class CorrectiveV4(Base):
    def issue(self): return self.case('ABQ','issue_needs_review')

    def test_source_supported_fixture(self):
        r, folder=self.run_(self.issue()); x=r['corrective_recommendations'][0]
        self.assertEqual(x['status'],'PROPOSED'); self.assertEqual(x['producer'],'fixture')
        self.assertTrue(x['suggestion']['id'].endswith('CA-collapse'))
        self.assertIn(x['suggestion']['text'],report_html.export(folder).read_text())
        self.assertEqual(replay.verify_case(folder)['audit_chain'],'PASS')

    def test_possible_discharge_cannot_call_model_or_confirm(self):
        c=self.issue(); c['field']['possible_discharge']='yes'
        r,folder=self.run_(c)
        self.assertEqual(r['status'],'ESCALATE'); self.assertEqual(r['corrective_actions'][0]['status'],'ESCALATE')
        self.assertIsNone(r['corrective_recommendations'][0]['suggestion'])
        self.assertIsNone(r['corrective_actions'][0]['completion_due'])
        with self.assertRaises(PermissionError): action_review.confirm(folder,'F01',r['inspector_of_record'],'repair')
        with self.assertRaises(PermissionError): dispatch('dismiss_alert',{}, {'policy':P,'tools':{}})

    def test_unknown_discharge_escalates(self):
        c=self.issue(); c['field']['possible_discharge']='not_recorded'
        r,_=self.run_(c); self.assertEqual(r['corrective_actions'][0]['status'],'ESCALATE')
        self.assertIsNone(r['corrective_recommendations'][0]['suggestion'])

    def test_conflicting_note_escalates(self):
        c=self.issue(); c['field']['observation_note']='Muddy water entering a stream via collapsed fence.'
        r,_=self.run_(c); self.assertEqual(r['corrective_actions'][0]['status'],'ESCALATE')
        self.assertTrue(any('despite No' in x for x in r['escalations']))

    def test_ambiguous_multiple_controls(self):
        c=self.issue(); c['field']['controls']['inlet_protection']='failed'
        r,_=self.run_(c); self.assertEqual(r['corrective_actions'][0]['status'],'ESCALATE')

    def test_blank_no_recommendations(self):
        r,_=self.run_(self.case()); self.assertEqual(r['corrective_recommendations'],[])

    def test_invalid_model_id_and_extra_fields(self):
        for reply in [{'option_id':'invented'}, {'option_id':'x','status':'DRAFT'}, {'option_id':'x','deadline':'tomorrow'}]:
            with self.assertRaises(ValueError): corrective_assist.validate_selection(reply,[{'id':'x'}])

    def test_fake_model_recommendation_and_malicious_rejection(self):
        for behavior in ['good','malicious']:
            srv,url=fake_ollama.start(behavior)
            try: r,folder=self.run_(self.issue(),mode='ollama',cfg=dict(OFF,base_url=url))
            finally: srv.shutdown(); srv.server_close()
            self.assertTrue(any(c['purpose']=='corrective_action' for c in r['model_use']['calls']))
            if behavior=='good': self.assertEqual(r['corrective_recommendations'][0]['producer'],'ollama')
            else:
                self.assertEqual(r['status'],'ESCALATE'); self.assertIsNone(r['corrective_recommendations'][0]['suggestion'])
            self.assertEqual(r['inspection_status'],'NOT_COMPLETED')

    def test_human_confirmation_and_transfer(self):
        r,folder=self.run_(self.issue()); who=r['inspector_of_record']; a=r['corrective_actions'][0]
        with self.assertRaises(PermissionError): governance.review_case(folder,'Reviewer','approve',policy=P)
        with self.assertRaises(PermissionError): action_review.confirm(folder,'F01','Other person','repair')
        action_review.confirm(folder,'F01',who,'Inspector-edited repair','Photo reference A')
        self.assertIn('Inspector-edited repair',report_html.export(folder).read_text())
        self.assertEqual(json.loads((folder/'report.json').read_text())['corrective_actions'][0],a)
        governance.review_case(folder,'Reviewer','approve',policy=P)
        doc=json.loads(next(field_app_adapter.OUTBOX.glob('*.json')).read_text())
        self.assertEqual(doc['template_sections']['human_action_confirmations']['F01']['confirmed_action'],'Inspector-edited repair')
        self.assertEqual(doc['template_sections']['escalations'],r['escalations']); self.assertFalse(doc['inspection_completed'])
        with self.assertRaises(PermissionError): action_review.confirm(folder,'F01',who,'new action')
        self.assertEqual(replay.verify_case(folder)['audit_chain'],'PASS')

    def test_tampered_confirmation_refused(self):
        r,folder=self.run_(self.issue()); action_review.confirm(folder,'F01',r['inspector_of_record'],'repair')
        p=folder/action_review.FILE; p.write_text(p.read_text().replace('repair','ignore'))
        with self.assertRaises(ValueError): governance.review_case(folder,'Reviewer','approve',policy=P)
