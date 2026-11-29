"""Bounded corrective-action matching. Only IDs of retrieved teaching options enter the draft.
Neither the model nor this module changes engineering deadlines or escalation decisions.
"""
from engine import dt

# Synthetic plan supplement, NOT an EPA repair prescription or approved project SWPPP.
OPTIONS = {
 'silt_fence': [('tear','failed','Torn fabric or damaged section','Repair or replace damaged fabric/sections and restore anchoring in accordance with the site detail.'),
                ('collapse','failed','Undercutting, leaning, collapsed posts or flat fabric','Restore posts, fabric and anchoring to the site detail; have the inspector assess the affected extent.'),
                ('sediment','needs_maintenance','Sediment accumulation','Remove accumulated sediment as specified in the site plan and inspect fence stability.'),
                ('maintenance','needs_maintenance','Other maintenance','Assess and restore the fence to the approved site detail; document the maintenance needed.')],
 'inlet_protection': [('clog','needs_maintenance','Clogging or sediment buildup','Remove accumulated sediment and debris safely and restore drainage capacity in accordance with the site detail.'),
                      ('maintenance','needs_maintenance','Other maintenance','Inspect and maintain the inlet protection according to the approved site detail.'),
                      ('damage','failed','Damaged or displaced protection','Repair or replace damaged inlet protection to the approved site detail and check for bypass.'),
                      ('missing','failed','Missing protection','Have the inspector arrange restoration of inlet protection to the approved site detail.')],
 'stabilized_exit': [('tracking','needs_maintenance','Sediment tracked onto pavement','Remove tracked sediment using an approved method that does not wash sediment into drains; restore the exit surface.'),
                     ('maintenance','needs_maintenance','Other maintenance','Maintain the stabilized exit to the approved site detail and check for tracking.'),
                     ('surface','failed','Failed or missing stabilization','Restore stabilized exit materials and dimensions to the approved site detail; assess tracking.'),
                     ('damage','failed','Damaged exit','Repair the damaged exit to the approved site detail and check for sediment tracking.')]
}

def supplement(clause):
    """Explicitly synthetic source excerpts, attached to the specific site plan section."""
    return [dict(id=f"{clause['id']} / CA-{key}", condition=cond, applies_to=label, text=text,
                 citation=f"{clause['id']} / teaching corrective-action supplement CA-{key}", version=clause['version'])
            for key,cond,label,text in OPTIONS.get(clause['control'], [])]


def candidates(hits, control, condition):
    matches=[h for h in hits if h['control']==control]
    if len(matches)!=1: return []
    return [x for x in supplement(matches[0]) if x['condition']==condition]


def validate_selection(reply, options):
    if not isinstance(reply,dict) or set(reply)!={'option_id'} or not isinstance(reply['option_id'],str):
        raise ValueError('Expected only one option_id; no free text, deadline or status')
    if reply['option_id']=='NONE': return None
    match=[x for x in options if x['id']==reply['option_id']]
    if len(match)!=1: raise ValueError('Unretrieved or inapplicable corrective-action ID')
    return match[0]


def build(report, case, hits, ask_choice=None):
    """One field deficiency per practice form; ambiguous scope goes to a human.
    No suggestion for an escalated deficiency; never treats missing discharge as no.
    Fixture selects an example by matching keywords, otherwise requires review.
    """
    f=case['field']; actions=report['corrective_actions']; out=[]; issues=[]
    controls=[(k,v) for k,v in f['controls'].items() if v in ('failed','needs_maintenance')]
    if not actions: return out,issues
    for a in actions:
        entry={'id':a['id'],'status':'NEEDS_HUMAN','producer':'none','suggestion':None,'reason':None,
               'tracking':'NEEDS_ASSESSMENT' if not a['completion_due'] else ('OVERDUE_AS_OF_REPLAY' if dt(a['completion_due'])<dt(report['as_of']) else 'OPEN_AS_OF_REPLAY')}
        if a['status']=='ESCALATE' or f.get('possible_discharge')!='no':
            entry['reason']='Possible or unassessed discharge, or other unresolved engineering classification. Human assessment first.'
        elif len(controls)!=1:
            entry['reason']='Select exactly one affected control per field record; separate deficiencies need separate classifications.'
        else:
            control,condition=controls[0]; entry['control']=control
            opts=candidates(hits,control,condition)
            if not opts: entry['reason']='No unambiguous corrective-action source for this control and condition.'
            else:
                try:
                    if ask_choice:
                        reply=ask_choice({'task':'corrective_action','observation':a['note'],'control':control,'condition':condition,
                                          'options':opts,'schema':{'option_id':'one listed ID or NONE'}})
                        producer='ollama'
                    else:
                        # Deterministic fixture, not AI. Known demo observations map to options.
                        note=a['note'].lower(); key=None
                        for words, k in [(('tear','torn'),'tear'),(('undercut','leaning','collapsed','flat','posts'),'collapse'),(('clog','block','debris'),'clog'),(('missing',),'missing'),(('tracking','tracked'),'tracking'),(('surface',),'surface'),(('sediment','buildup'),'sediment'),(('damag',),'damage')]:
                            if any(w in note for w in words) and any(x['id'].endswith('CA-'+k) for x in opts): key=k; break
                        match=next((x for x in opts if key and x['id'].endswith('CA-'+key)),None)
                        reply={'option_id':match['id'] if match else 'NONE'}; producer='fixture'
                    selected=validate_selection(reply,opts)
                    if selected is None: entry['reason']='No supported match; inspector must specify the action.'
                    else: entry.update(status='PROPOSED',producer=producer,suggestion=selected)
                except Exception as e: entry['reason']='Corrective action selection rejected: '+str(e)
        if entry['reason']: issues.append(f"Corrective item {a['id']}: {entry['reason']}")
        out.append(entry)
    return out,issues
