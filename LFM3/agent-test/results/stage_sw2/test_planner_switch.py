"""再実行: PLANNER=lfm3 PLAN_THINK=on python3 -I results/stage_sw2/test_planner_switch.py
          PLANNER=lfm3 PLAN_THINK=off python3 -I results/stage_sw2/test_planner_switch.py
          PLANNER=lfm3 PLAN_THINK=off PLAN_SCHEMA=1 python3 -I results/stage_sw2/test_planner_switch.py"""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

root = Path(__file__).resolve().parents[2]
assert os.environ.get('PLANNER') == 'lfm3'
spec = importlib.util.spec_from_file_location('run_ca', root / 'results/stage_ca/run_ca.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
requests = []

def check_requests(split, fix, think):
    if think == 'off':
        assert split.get('chat_template_kwargs') == {'enable_thinking': False}
        assert fix.get('chat_template_kwargs') == {'enable_thinking': False}
        assert (split['max_tokens'], fix['max_tokens']) == (2500, 2000)
    else:
        assert 'chat_template_kwargs' not in split and 'chat_template_kwargs' not in fix
        assert (split['max_tokens'], fix['max_tokens']) == (8000, 8000)

def check_schema(split, fix, enabled, allowed):
    for request, minimum, maximum in ((split, 1, 6), (fix, 0, 3)):
        if not enabled:
            assert 'response_format' not in request
            continue
        expected = {'type': 'object', 'properties': {'steps': {'type': 'array', 'minItems': minimum, 'maxItems': maximum,
                    'items': {'type': 'object', 'properties': {'file': {'type': 'string', 'enum': allowed},
                    'instruction': {'type': 'string', 'maxLength': 800}}, 'required': ['file', 'instruction'],
                    'additionalProperties': False}}}, 'required': ['steps'], 'additionalProperties': False}
        assert request['response_format'] == {'type': 'json_schema', 'json_schema': {'name': 'steps', 'schema': expected}}

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        requests.append(request)
        assert request['model'] == 'LFM3-1.7B'
        response = {'choices': [{'message': {'content': json.dumps({'steps': [{'file': 'pantry/store.py', 'instruction': 'edit'}]}), 'reasoning_content': 'test reasoning'}}]}
        body = json.dumps(response).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass

server = HTTPServer(('127.0.0.1', 0), Handler)
thread = threading.Thread(target=server.serve_forever)
thread.start()
try:
    module.BONSAI = (f'http://127.0.0.1:{server.server_port}/v1/chat/completions', module.BONSAI[1])
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
        steps, error, _, _ = module.bonsai('split test', directory, 'split', max_tokens=8000)
        assert error is None and steps == [{'file': 'pantry/store.py', 'instruction': 'edit'}]
        assert Path(directory, 'split_reasoning.txt').read_text() == 'test reasoning'
        print('PASS: steps parsed and split_reasoning.txt matches response')
        module.run_dy_d.snap = lambda ws: {}
        module.run_dy_d.diff_text = lambda before, after: ''
        module.do_steps = lambda *args: None
        module.tests = lambda ws: (True, '')
        task = module.TASKS['X-1']
        allowed = [f for f in task['allowed'] if f.endswith('.py')]
        assert allowed == ['pantry/store.py', 'pantry/cli.py']
        result = module.run_one(task, directory, directory)
        assert result['split_err'] is None and result['fix_err'] is None
        split, fix = requests[-2:]
        check_requests(split, fix, module.PLAN_THINK)
        check_schema(split, fix, module.PLAN_SCHEMA == '1', allowed)
        if module.PLAN_SCHEMA == '1':
            broken_schema = json.loads(json.dumps(split))
            broken_schema['response_format']['json_schema']['schema']['properties']['steps']['minItems'] = 0
            try:
                check_schema(broken_schema, fix, True, allowed)
            except AssertionError:
                print('PASS: corrupted split schema rejected')
            else:
                raise AssertionError('corrupted schema accepted')
        broken = dict(split, max_tokens=-1)
        try:
            check_requests(broken, fix, module.PLAN_THINK)
        except AssertionError:
            print('PASS: corrupted split token limit rejected')
        else:
            raise AssertionError('corrupted request accepted')
        print(f"PASS: {module.PLAN_THINK} split/fix request bodies and token limits")
finally:
    server.shutdown()
    thread.join()
    server.server_close()
