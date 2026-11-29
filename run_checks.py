"""Builder regression tests; fake model tests are not live or independent validation."""
import unittest,json,time
from pathlib import Path
root=Path(__file__).resolve().parent
class Recorded(unittest.TextTestResult):
    def __init__(self,*a,**k):super().__init__(*a,**k);self.by={}
    def rec(self,test,outcome):
        name=test.__class__.__module__;d=self.by.setdefault(name,{'passed':0,'failed':0,'skipped':0});d[outcome]+=1
    def addSuccess(self,t):super().addSuccess(t);self.rec(t,'passed')
    def addFailure(self,t,e):super().addFailure(t,e);self.rec(t,'failed')
    def addError(self,t,e):super().addError(t,e);self.rec(t,'failed')
    def addSkip(self,t,reason):super().addSkip(t,reason);self.rec(t,'skipped')
    def addSubTest(self,t,sub,err):
        super().addSubTest(t,sub,err)
        if err:self.rec(t,'failed')
suite=unittest.defaultTestLoader.discover(str(root/'tests'));t=time.perf_counter();result=unittest.TextTestRunner(verbosity=2,resultclass=Recorded).run(suite)
summary={'suite':'builder regression','tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped),'skipped_reasons':[str(x[1]) for x in result.skipped],'by_suite':result.by,'runtime_seconds':time.perf_counter()-t,'live_model_tested':False,'independent_verification':False}
(root/'outputs').mkdir(exist_ok=True);(root/'outputs/builder_test_results.json').write_text(json.dumps(summary,indent=2));raise SystemExit(not result.wasSuccessful())
