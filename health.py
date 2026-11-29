"""Health check for the demo machine (Lab 11).  Run:  py health.py   (add --live to test IEM)"""
import json, sys, platform, importlib
from pathlib import Path
import governance, ollama_client, stations

ROOT = Path(__file__).resolve().parent


def check(live=False):
    out = []
    def add(name, ok, detail): out.append({'check': name, 'ok': ok, 'detail': detail})
    add('Python 3.11 or newer', sys.version_info >= (3, 11), platform.python_version())
    for mod in ('streamlit', 'altair', 'openpyxl'):
        try: importlib.import_module(mod); add(f'Package {mod}', True, 'installed')
        except ImportError: add(f'Package {mod}', False, 'missing: py -m pip install -r requirements.txt')
    try:
        governance.validate(json.loads((ROOT / 'data/policy.json').read_text())); add('Policy file valid', True, 'data/policy.json')
    except Exception as e: add('Policy file valid', False, str(e))
    m = stations.cached_snapshot_meta()
    n=ROOT/'sources/november_hourly.meta.json'
    m=json.loads(n.read_text(encoding='utf-8')) if n.exists() else m
    add('Cached November rainfall snapshot', (ROOT/'sources/november_hourly.csv').exists(), m.get('observations_utc','missing'))
    add('Cached station list', (ROOT / 'sources/NM_ASOS.geojson').exists(), 'sources/NM_ASOS.geojson')
    h = ollama_client.health()
    add('Ollama reachable', h['reachable'], h['error'] or f"version {h['version']}")
    add(f"Model {h['model']} pulled", h['model_present'], ', '.join(h['models']) or 'none')
    if live:
        ok, err = stations.network_reachable(); add('IEM reachable (live weather)', ok, err or 'reachable')
    try:
        p = ROOT / 'outputs' / '.write_test'; p.write_text('ok'); p.unlink(); add('outputs/ writable', True, 'ok')
    except OSError as e: add('outputs/ writable', False, str(e))
    t = ROOT / 'outputs/builder_test_results.json'
    if t.exists():
        r = json.loads(t.read_text()); add('Last test run', r['failures'] == 0 and r['errors'] == 0 and not r.get('skipped',0), f"{r['tests']} tests, {r['failures']} failures, {r['errors']} errors, {r.get('skipped',0)} skipped")
    return out


if __name__ == '__main__':
    res = check('--live' in sys.argv)
    for r in res: print(('OK   ' if r['ok'] else 'WARN ') + r['check'] + ': ' + r['detail'])
    must = [r for r in res if not r['ok'] and not r['check'].startswith(('Ollama', 'Model', 'IEM'))]
    print('READY for the offline demo' if not must else 'NOT READY: fix the WARN lines above')
    print('Ollama: ' + ('ready' if all(r['ok'] for r in res if r['check'].startswith(('Ollama', 'Model'))) else
                        'not ready, the app will label runs "Fixture replay"'))
