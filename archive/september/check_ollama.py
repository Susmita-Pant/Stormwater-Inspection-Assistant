"""Prove that THIS computer made a real Ollama call.  Run:  py check_ollama.py

Sends a random code word to the configured model and checks three things only a real
Ollama server provides: the code word comes back, the server names the model it ran, and
the reply carries Ollama's own timing and token counts. Writes outputs/ollama_check.json.
"""
import json, secrets, sys, time
from pathlib import Path
import ollama_client

ROOT = Path(__file__).resolve().parent


def main():
    cfg = ollama_client.load_config(); h = ollama_client.health(cfg, timeout=5)
    print(f"Ollama at {cfg['base_url']}: {'reachable, version ' + str(h['version']) if h['reachable'] else 'NOT reachable'}")
    if not h['reachable']: print('FAIL:', h['error']); return 1
    print(f"Models pulled: {', '.join(h['models']) or 'none'}")
    if not h['model_present']: print('FAIL:', h['error']); return 1
    word = 'CHECK-' + secrets.token_hex(4).upper(); log = ollama_client.CallLog(); t = time.time()
    try:
        reply = ollama_client.chat_json('Return only JSON.', {'task': f'Return {{"code": "{word}"}} exactly.'}, cfg, log, 'check')
    except Exception as e:
        print('FAIL: call did not complete:', e); return 1
    c = log[-1]
    checks = {'code word returned': reply.get('code') == word,
              'server named a model': bool(c.get('server_model')),
              'Ollama timing present (total_duration_ns > 0)': (c.get('total_duration_ns') or 0) > 0,
              'Ollama token count present (eval_count > 0)': (c.get('eval_count') or 0) > 0}
    for k, v in checks.items(): print(('PASS ' if v else 'FAIL ') + k)
    out = {'checked_unix': t, 'config': cfg, 'health': h, 'code_word': word, 'reply': reply, 'call': c, 'checks': checks,
           'result': 'PASS' if all(checks.values()) else 'FAIL'}
    (ROOT / 'outputs').mkdir(exist_ok=True); (ROOT / 'outputs/ollama_check.json').write_text(json.dumps(out, indent=2))
    print(f"{out['result']}: model {c.get('server_model')} answered in {c['seconds']} s "
          f"({c.get('eval_count')} output tokens). Saved outputs/ollama_check.json")
    if checks['server named a model'] and not checks['code word returned']:
        print('Note: the model ran but did not copy the code word exactly. The call was real; small models sometimes do this. Run again.')
    return 0 if all(checks.values()) else 1


if __name__ == '__main__': sys.exit(main())
