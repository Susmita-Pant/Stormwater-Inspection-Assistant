import copy,json,unittest
from pathlib import Path
from governance import gate,validate
P=json.loads((Path(__file__).resolve().parents[1]/'data/policy.json').read_text())
class Policy(unittest.TestCase):
 def test_threshold(self):self.assertEqual(gate('prepare_visit',.79,P),'PENDING_APPROVAL')
 def test_policy_change(self):
  q=dict(P,confidence_threshold=.7,version='sandbox');self.assertEqual(gate('prepare_visit',.79,q),'LOCAL_DRAFT_ALLOWED')
 def test_forbidden(self):
  for action in ['complete_inspection','edit_threshold','dismiss_alert','submit','unknown']:self.assertEqual(gate(action,1,P),'REFUSED')
 def test_discharge(self):self.assertEqual(gate('review_discharge',1,P),'HUMAN_ONLY')
 def test_bad_policy(self):
  with self.assertRaises(ValueError):validate(dict(P,confidence_threshold=-1))
