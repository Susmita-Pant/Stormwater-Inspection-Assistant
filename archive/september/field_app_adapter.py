"""SIMULATED field inspection app adapter. No vendor app is connected.

Stand-in for the contractor's field inspection app (the team has not yet named the real
one; see docs/field_app_adapter.md). It shows the two directions an integration needs:

  READ   field_app_sim/export/<case>.json   inspection history and field observations, in
                                            the shape a nightly app export would have.
                                            The agent reads this; it never edits it.
  WRITE  field_app_sim/outbox/<case>__<run>.json
                                            a draft inspection report mapped to the EPA CGP
                                            inspection report template. Written ONLY by
                                            governance.review_case() after a named person
                                            approves. Status is always DRAFT_PENDING_INSPECTOR.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXPORT = ROOT / 'field_app_sim' / 'export'
OUTBOX = ROOT / 'field_app_sim' / 'outbox'
FORMAT_IN = 'simulated-field-app-export/1'
FORMAT_OUT = 'simulated-field-app-draft-import/1'
ALLOWED_STATUS = 'DRAFT_PENDING_INSPECTOR'


def write_export(case):
    """Produce the export record the field app would hand us for this case."""
    import practice
    inspections, deficiencies, baseline, notes = practice.field_to_records(case)
    f = case['field']
    rec = {'format': FORMAT_IN, 'simulated': True, 'site_id': case['site']['id'], 'site_name': case['site']['name'],
           'exported_utc': datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
           'record_source': practice.FIELD_SOURCES[f['source']],
           'inspections': inspections, 'field_findings': deficiencies,
           'current_visit': {'inspector': f.get('inspector_of_record') or None,
                             'start_local': f.get('inspection_start_local'), 'end_local': f.get('inspection_end_local'),
                             'note': f.get('observation_note') or None, 'controls': f['controls'],
                             'possible_discharge': f['possible_discharge'], 'status': 'NOT_COMPLETED'}}
    EXPORT.mkdir(parents=True, exist_ok=True)
    p = EXPORT / f"{case['case_id']}.json"
    p.write_text(json.dumps(rec, indent=2))
    return p


def read_export(path):
    """Read an export. Only COMPLETED records signed by a named inspector count as history."""
    rec = json.loads(Path(path).read_text())
    if rec.get('format') != FORMAT_IN: raise ValueError('Unknown field app export format')
    insp = [i for i in rec['inspections'] if i.get('status') == 'COMPLETED' and i.get('inspector')]
    return insp, rec['field_findings']


def write_outbox(run_folder, report, review_record):
    """Draft import file for the field app. Refuses anything but a draft."""
    if review_record.get('decision') != 'approve' or not review_record.get('reviewer'):
        raise PermissionError('Outbox write requires a named human approval')
    if report.get('inspection_status') != 'NOT_COMPLETED':
        raise PermissionError('The agent never sends a completed inspection')
    import action_review
    confirmations=action_review.current(run_folder)
    if any(x['status']=='PROPOSED' and x['id'] not in confirmations for x in report.get('corrective_recommendations', [])):
        raise PermissionError('Corrective action confirmation required before draft transfer')
    ev = report['rain_evidence']; fo = report.get('field_observations') or {}
    doc = {
        'format': FORMAT_OUT, 'simulated_integration': True, 'status': ALLOWED_STATUS,
        'inspection_completed': False, 'certification': None, 'signature': None,
        'prepared_by': 'Stormwater agent draft (' + report['model_use']['label'] + ')',
        'reviewed_for_transfer_by': review_record['reviewer'], 'reviewed_utc': review_record['utc'],
        'run_id': report['run_id'], 'case_id': report['case']['case_id'],
        'template_sections': {
            'site_information': {'site_id': report['site_id'], 'site_name': report['site_name'],
                                 'site_label': report['case']['site']['label'],
                                 'lat': report['case']['site']['lat'], 'lon': report['case']['site']['lon']},
            'inspector': fo.get('inspector') or None,
            'inspection_date_and_times': {'start_local': fo.get('inspection_start_local'), 'end_local': fo.get('inspection_end_local')},
            'weather_information': {'station_id': ev['station_id'], 'station_name': ev.get('station_name'),
                                    'distance_km': ev['distance_km'], 'rain_source': report['case']['rain_source'].get('label'),
                                    'storm_events': ev['events'], 'threshold_in': report['explanation']['threshold_in']},
            'reason_for_inspection': [d['kind'] + ': ' + d['state'] for d in report['due_list']],
            'controls_to_inspect': [{'control': c['control'], 'task': c['task'], 'citation': c['citation'],
                                     'observed_condition': (fo.get('controls') or {}).get(c['control'], 'not_recorded')}
                                    for c in report['checklist']],
            'corrective_actions': report['corrective_actions'],
            'corrective_recommendations': report.get('corrective_recommendations', []),
            'human_action_confirmations': confirmations,
            'escalations': report.get('escalations', []),
            'certification': 'To be completed by the inspector of record in the field app'}}
    if doc['status'] != ALLOWED_STATUS or doc['inspection_completed']:
        raise PermissionError('Only drafts may be written')
    OUTBOX.mkdir(parents=True, exist_ok=True)
    p = OUTBOX / f"{report['case']['case_id']}__{report['run_id'][:8]}.json"
    p.write_text(json.dumps(doc, indent=2, default=str))
    return p
