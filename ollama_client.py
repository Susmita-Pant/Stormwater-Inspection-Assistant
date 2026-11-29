"""Local Ollama client: configuration, health check and one JSON chat call.

Every call is recorded with the telemetry Ollama itself returns (total_duration,
eval_count ...). Those fields come from the server, so a run that shows them made a real
model call. Fixture replay never touches this module.
"""
import json, time, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / 'ollama_config.txt'
DEFAULTS = {'base_url': 'http://127.0.0.1:11434', 'model': 'llama3.2:3b', 'timeout_seconds': '120', 'keep_alive': '30m'}


def load_config(path=CONFIG):
    cfg = dict(DEFAULTS)
    if Path(path).exists():
        for line in Path(path).read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1); cfg[k.strip()] = v.strip()
    return cfg


def _get(cfg, path, timeout):
    with urllib.request.urlopen(cfg['base_url'].rstrip('/') + path, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))


def health(cfg=None, timeout=2.0):
    """Is Ollama reachable, and is the configured model pulled?"""
    cfg = cfg or load_config()
    out = {'base_url': cfg['base_url'], 'model': cfg['model'], 'reachable': False, 'version': None,
           'model_present': False, 'models': [], 'error': None, 'checked_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    try:
        out['version'] = _get(cfg, '/api/version', timeout).get('version')
        out['reachable'] = True
        out['models'] = [m.get('name') for m in _get(cfg, '/api/tags', timeout).get('models', [])]
        want = cfg['model']
        out['model_present'] = any(n == want or n == want + ':latest' or n.split(':')[0] == want for n in out['models'])
        if not out['model_present']:
            out['error'] = f"Model {want} is not pulled. Run: ollama pull {want}"
    except (urllib.error.URLError, OSError, ValueError) as e:
        out['error'] = f"Ollama not reachable at {cfg['base_url']} ({getattr(e, 'reason', e)}). Open the Ollama app or run: ollama serve"
    return out


class CallLog(list):
    """List of call records for one run."""
    def successes(self): return [c for c in self if c['ok']]


def chat_json(system, payload, cfg=None, log=None, purpose='call'):
    """Send one JSON-mode chat to Ollama and return the parsed JSON reply."""
    cfg = cfg or load_config()
    schema = None
    if purpose == 'check':
        schema = {'type':'object','properties':{'code':{'type':'string'}},'required':['code'],'additionalProperties':False}
    elif payload.get('task') == 'route':
        schema={'type':'object','properties':{'tool':{'type':'string','enum':payload['allowed_tools']},'reason':{'type':'string'}},'required':['tool','reason'],'additionalProperties':False}
    elif payload.get('task') == 'corrective_action':
        schema={'type':'object','properties':{'option_id':{'type':'string','enum':[x['id'] for x in payload['options']]+['NONE']}},'required':['option_id'],'additionalProperties':False}
    body = json.dumps({'model': cfg['model'], 'stream': False, 'format': schema or 'json', 'keep_alive': cfg.get('keep_alive', '30m'),
                       'options': {'temperature': 0, 'num_predict': 100},
                       'messages': [{'role': 'system', 'content': system},
                                    {'role': 'user', 'content': json.dumps(payload)}]}).encode()
    req = urllib.request.Request(cfg['base_url'].rstrip('/') + '/api/chat', data=body, headers={'Content-Type': 'application/json'})
    started = time.perf_counter(); rec = {'purpose': purpose, 'model': cfg['model'], 'ok': False}
    try:
        with urllib.request.urlopen(req, timeout=float(cfg['timeout_seconds'])) as r:
            resp = json.load(r)
        rec.update(ok=True, seconds=round(time.perf_counter() - started, 3),
                   server_model=resp.get('model'), total_duration_ns=resp.get('total_duration'),
                   load_duration_ns=resp.get('load_duration'), prompt_eval_count=resp.get('prompt_eval_count'),
                   eval_count=resp.get('eval_count'),
                   tokens=(resp.get('prompt_eval_count') or 0) + (resp.get('eval_count') or 0))
        content = resp['message']['content']
        rec['raw_response']=content[:8000]
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            rec['ok'] = False; rec['error'] = 'Reply was not valid JSON'
            raise ValueError('Model reply was not valid JSON')
    except (urllib.error.URLError, OSError, KeyError) as e:
        rec.update(ok=False, seconds=round(time.perf_counter() - started, 3), error=str(getattr(e, 'reason', e)))
        raise RuntimeError(f'Ollama call failed: {rec["error"]}') from None
    finally:
        if log is not None: log.append(rec)
