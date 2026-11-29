"""Create a fresh illustrative six-site input set. Preserve manually edited inputs."""
import json
from pathlib import Path
root=Path(__file__).parent
raw=json.loads((root/'data/roi_inputs_sample.json').read_text())
for k,v in raw.items():
    if k.startswith('_'):continue
    v.update(provenance='assumed',source='Lab 13 illustrative input; replace with stormwater pilot evidence')
raw['queries_per_month'].update(value=120,source='Scenario: six locations times twenty workdays')
raw['escalation_rate'].update(value=1.0,provenance='measured',source='outputs/six_demo/reports.json: six of six replay sites required review; single archived week')
raw['_note']='Stormwater scenario. Query = one site preparation report. Monetary estimates are illustrative.'
with (root/'roi_inputs.json').open('x') as f:json.dump(raw,f,indent=2)
