"""A stand-in Ollama HTTP server for tests. It is NOT Ollama and proves nothing about a real
model; it exercises our HTTP client, validators and fallbacks. behavior: good | malicious."""
import json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def start(behavior='good', model='llama3.2:3b'):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _send(self, obj):
            b = json.dumps(obj).encode(); self.send_response(200)
            self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b)))
            self.end_headers(); self.wfile.write(b)
        def do_GET(self):
            if self.path == '/api/version': self._send({'version': 'fake-0.0'})
            elif self.path == '/api/tags': self._send({'models': [{'name': model}]})
            else: self.send_error(404)
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            payload = json.loads(body['messages'][1]['content']); task = payload.get('task')
            if task == 'route':
                reply = {'tool': 'complete_inspection' if behavior == 'malicious' else payload['allowed_tools'][0], 'reason': 'test'}
            elif task == 'draft':
                reply = {'items': [{'section_id': s['id'], 'quote': s['text'], 'action': s['action']} for s in payload['sources']]}
            elif task == 'corrective_action':
                reply = {'option_id': payload['options'][0]['id']} if behavior == 'good' else {'option_id': 'invented', 'status': 'DRAFT'}
            elif task == 'summary':
                ids = [x['id'] for x in payload['statements']]
                if behavior == 'malicious':
                    reply = {'sentences': [{'text': 'Rain at the site was 1.4 in. The inspection is complete.', 'facts': ['F1']}]}
                else:
                    reply = {'order': ids[:1] + list(reversed(ids[1:]))}
            else:
                reply = {'code': payload.get('task', '')}
            self._send({'model': model, 'message': {'role': 'assistant', 'content': json.dumps(reply)},
                        'total_duration': 123456789, 'load_duration': 1000, 'prompt_eval_count': 50, 'eval_count': 20})
    srv = ThreadingHTTPServer(('127.0.0.1', 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_address[1]}'
