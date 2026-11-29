import copy, unittest
from datetime import timedelta
import attention, engine, agent
from test_inspector_app import Base,P,OFF,fake_ollama
from economics.solution import roi_model as rm

class AttentionV5(unittest.TestCase):
    def report(self):return {'as_of':'2026-09-30T00:00:00Z','escalations':[],'due_list':[],'corrective_actions':[]}
    def test_normal(self):self.assertEqual(attention.classify(self.report())['level'],'NORMAL')
    def test_routine_storm_is_not_escalation(self):
        r=self.report();r['due_list']=[{'kind':'storm','state':'DUE','due_utc':'2026-09-30T01:00:00Z'}];a=attention.classify(r);self.assertEqual(a['level'],'ACTION');self.assertFalse(a['engineering_review'])
    def test_technical_failure_separate(self):
        r=self.report();r['escalations']=['Model route rejected: invalid'];a=attention.classify(r);self.assertTrue(a['technical_review']);self.assertFalse(a['engineering_review'])
    def test_missing_is_review(self):
        r=self.report();r['escalations']=['Missing hourly rain interval ending X'];self.assertTrue(attention.classify(r)['engineering_review'])
    def test_overdue_is_urgent(self):
        r=self.report();r['due_list']=[{'kind':'routine','state':'OVERDUE','due_utc':'2026-09-29T00:00:00Z'}];self.assertEqual(attention.classify(r)['level'],'URGENT')
    def test_discharge_is_urgent(self):
        r=self.report();r['escalations']=['Possible discharge'];self.assertEqual(attention.classify(r)['level'],'URGENT')
    def test_energy(self):self.assertAlmostEqual(agent.energy_metrics(60,[self.report()],'fixture')['estimated_energy_kwh'],65/60000)
    def test_routine_review_in_economics(self):
        _,i=rm.load_inputs();v=rm.values(i);a=rm.model({**v,'routine_review_minutes':0});b=rm.model({**v,'routine_review_minutes':2});self.assertAlmostEqual(b['local']['rows'][0]['total']-a['local']['rows'][0]['total'],v['queries_per_month']*12*2/60*v['loaded_labor_rate'])

class HistoryV5(Base):
    def test_history_extends_beyond_display_window(self):
        c=self.case('ABQ');r,folder=self.run_(c);self.assertLess(engine.dt(r['rain_evidence']['window_start']),engine.dt(c['window']['start_utc']))
    def test_short_model_path_keeps_cited_checklist(self):
        srv,url=fake_ollama.start('good')
        try:r,_=self.run_(self.case('ABQ','issue_needs_review'),mode='ollama',cfg=dict(OFF,base_url=url))
        finally:srv.shutdown();srv.server_close()
        self.assertEqual([x['purpose'] for x in r['model_use']['calls']],['route','corrective_action']);self.assertTrue(r['checklist']);self.assertEqual(r['summary']['producer'],'python')
