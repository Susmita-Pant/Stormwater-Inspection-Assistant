"""Presentation and measurement of review workload; never overrides the policy gate."""
from engine import dt

def classify(report):
    items=[]
    def add(level,kind,reason):
        item=dict(level=level,kind=kind,reason=reason)
        if item not in items: items.append(item)
    for issue in report.get('escalations',[]):
        s=issue.lower()
        tech=any(x in s for x in ('model route rejected','checklist fallback','model unavailable','selection rejected','tool failure'))
        urgent=('possible discharge' in s or 'off-site' in s or 'discharge' in s and 'reconcile' in s)
        add('URGENT' if urgent else 'REVIEW','technical' if tech else 'engineering',issue)
    for due in report.get('due_list',[]):
        if due['state'] in ('OVERDUE','COMPLETED_LATE'):
            add('URGENT','engineering',f"{due['kind'].title()} inspection {due['state'].lower().replace('_',' ')}: {due['due_utc']}")
        elif due['state']=='DUE': add('ACTION','routine',f"Storm inspection due: {due['due_utc']}")
    for a in report.get('corrective_actions',[]):
        if a['status']=='ESCALATE': add('URGENT','engineering',a.get('reason','Deficiency requires human assessment'))
        elif any(a.get(k) and dt(a[k])<dt(report['as_of']) for k in ('completion_due','record_due')):
            add('URGENT','engineering',f"Corrective action {a['id']} has an elapsed record or completion deadline; verify status")
        else: add('ACTION','routine',f"Open corrective action {a['id']}; inspector must verify completion")
    severity={'NORMAL':0,'ACTION':1,'REVIEW':2,'URGENT':3}
    level=max((i['level'] for i in items),key=severity.get,default='NORMAL')
    return {'level':level,'items':items,'engineering_review':any(i['kind']=='engineering' and i['level'] in ('REVIEW','URGENT') for i in items),'technical_review':any(i['kind']=='technical' for i in items),'routine_action':any(i['kind']=='routine' for i in items)}

def metrics(reports):
    n=len(reports); a=[classify(r) for r in reports]
    return {k:sum(x[k] for x in a)/n if n else None for k in ('engineering_review','technical_review','routine_action')}
