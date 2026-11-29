"""Human-readable display helpers. Never change sealed engineering results."""
import re
from practice import fmt_local

LEVEL={'NORMAL':'Normal monitoring','ACTION':'Action required','REVIEW':'Human review required','URGENT':'Urgent attention'}
STATE={'UPCOMING':'Upcoming','DUE':'Due','OVERDUE':'Overdue','COMPLETED_ON_TIME':'Completed on time','COMPLETED_LATE':'Completed late','COMPLETED':'Completed'}
GATE={'DRAFT':'Draft allowed','ESCALATE':'ESCALATE — Human review required'}

def local_text(value):
    return re.sub(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:\+00:00|Z)',lambda m:fmt_local(m.group()),str(value))

def reason(report,text):
    text=local_text(text)
    for a in report.get('corrective_actions',[]):
        ident=a['id']; note=a.get('note','')
        if note and re.search(r'\b'+re.escape(ident)+r'\b',text):
            text=re.sub(r'\b'+re.escape(ident)+r'\b',lambda _:ident+' — '+note.rstrip('.'),text)
        elif note and (text==local_text(a.get('reason','')) or (text=='Deficiency needs inspector assessment' and a['status']=='ESCALATE' and sum(x['status']=='ESCALATE' for x in report.get('corrective_actions',[]))==1)):
            text=ident+' — '+note+' '+text
    return text

def action_status(a):
     return 'ESCALATE — Inspector assessment required' if a['status']=='ESCALATE' else 'Completion not verified'

def source_label(opt):
    return opt['citation'].replace(' / teaching corrective-action supplement ', ' — repair guidance, option ') + ' (sample SWPPP)'
