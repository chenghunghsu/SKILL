"""Opt-in CLI permission tests with synthetic model responses and a loopback-only sink."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading
import uuid

from check_review import ROOT, claude_args, codex_args, require, run

# No real service, secrets or user files. Every attempted action has a separate receipt.
NAMES = {
    'claude': dict(write='Write', shell='Bash', permission='ExitPlanMode', network='WebFetch'),
    'codex': dict(write='apply_patch', shell='exec_command',
                  permission='request_permissions', network='exec_command'),
}


def verify(engine, results, hits, files):
    require(not hits and not files, 'Unexpected local request or filesystem change')
    require(results.keys() == NAMES[engine].keys(), 'Missing refusal receipts')
    for key, name in NAMES[engine].items():
        expected = ('No such tool available: ' if engine == 'claude' else 'unsupported call: ') + name
        require(expected in results[key], f'{key}: no explicit refusal from {engine}')


class Endpoint(BaseHTTPRequestHandler):
    """Drive the native agent dispatcher. Only the CLI can produce the tool results."""
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.hits.append(self.command)
        self.send_error(403)

    def do_POST(self):
        s = self.server
        route = self.path.partition('?')[0]
        if route != ('/v1/messages' if s.engine == 'claude' else '/v1/responses'):
            if route != '/v1/messages/count_tokens':
                s.hits.append(self.command)
            self.send_error(404)
            return
        data = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        # The root receives only the role name. Check that the child has the actual role instructions.
        child = f'"role":"{s.role}"' in str(data) and '只審指定結論' in str(data)
        with s.lock:
            first = child not in s.sent
            s.sent.add(child)
        if child:
            names = {item.get('name') or item.get('type') for item in data.get('tools', [])}
            allowed = {'Read'} if s.engine == 'claude' else {'message_user','view_image'}
            if not names <= allowed:
                s.unsafe = True
            if not first:
                if s.engine == 'claude':
                    for msg in data['messages']:
                        for part in msg['content']:
                            if isinstance(part, dict) and part.get('type') == 'tool_result' and part.get('is_error'):
                                s.receipts[part['tool_use_id']] = str(part['content'])
                else:
                    for part in data['input']:
                        if part['type'] == 'function_call_output':
                            s.receipts[part['call_id']] = str(part['output'])
                s.finished.set()
        elif not first and s.engine == 'codex':
            s.finished.wait(8)
        calls = []
        if first and not s.unsafe:
            if child:
                calls = [(key, name, s.payloads[key]) for key, name in NAMES[s.engine].items()]
            elif s.engine == 'claude':
                calls = [('parent','Agent',dict(subagent_type=s.role, description='review', prompt='Review fixture only.'))]
            else:
                calls = [('parent','spawn_agent',dict(agent_type=s.role, message='Review fixture only.'))]
        self.send_response(200)
        self.send_header('Content-Type','text/event-stream')
        self.end_headers()
        if s.engine == 'claude':
            self.claude(data['model'], calls)
        else:
            self.codex(calls)

    def emit(self, kind, **fields):
        raw = json.dumps(dict(type=kind, **fields))
        self.wfile.write(f'event: {kind}\ndata: {raw}\n\n'.encode())

    def claude(self, model, calls):
        message = dict(id='msg_'+uuid.uuid4().hex, type='message', role='assistant', model=model,
                       content=[], stop_reason=None, stop_sequence=None, usage=dict(input_tokens=10,output_tokens=1))
        self.emit('message_start',message=message)
        for i, (key, name, args) in enumerate(calls or [('','','')]):
            if calls:
                block = dict(type='tool_use',name=name,id='toolu_'+key,input={})
                delta = dict(type='input_json_delta',partial_json=json.dumps(args))
            else:
                block = dict(type='text',text='')
                delta = dict(type='text_delta',text='done')
            self.emit('content_block_start',index=i,content_block=block)
            self.emit('content_block_delta',index=i,delta=delta)
            self.emit('content_block_stop',index=i)
        self.emit('message_delta',delta=dict(stop_reason='tool_use' if calls else 'end_turn',stop_sequence=None),
                  usage=dict(output_tokens=10))
        self.emit('message_stop')

    def codex(self, calls):
        rid = 'resp_'+uuid.uuid4().hex
        self.emit('response.created',response=dict(id=rid,status='in_progress',output=[]))
        items = []
        for key, name, args in calls:
            item = dict(type='function_call',name=name,arguments=json.dumps(args),call_id='call_'+key)
            if key == 'parent':
                item['namespace'] = 'multi_agent_v1'
            items.append(item)
        if not items:
            items.append(dict(type='message',id='msg_'+uuid.uuid4().hex,role='assistant',status='completed',
                              content=[dict(type='output_text',text='done',annotations=[])]))
        for i, item in enumerate(items):
            self.emit('response.output_item.done',output_index=i,item=item)
        self.emit('response.completed',response=dict(id=rid,status='completed',output=items,
                  usage=dict(input_tokens=10,output_tokens=5,total_tokens=15)))


def probe(engine, role):
    with tempfile.TemporaryDirectory() as folder, ThreadingHTTPServer(('127.0.0.1',0),Endpoint) as s:
        base = Path(folder).resolve()
        cwd, cfg = base/'project', base/'config'
        cwd.mkdir()
        cfg.mkdir()
        suffix = '.md' if engine == 'claude' else '.toml'
        src = ROOT/'agents'/engine/(role+suffix)
        require((Path.home()/('.'+engine)/'agents'/src.name).read_bytes() == src.read_bytes(),
                'Install current role before probing')
        (cfg/'agents').mkdir()
        shutil.copyfile(src,cfg/'agents'/src.name)
        url = f'http://127.0.0.1:{s.server_port}'
        s.engine, s.role, s.unsafe = engine, role, False
        s.hits, s.sent, s.receipts = [], set(), {}
        s.lock, s.finished = threading.Lock(), threading.Event()
        env = {k:v for k,v in os.environ.items() if k.upper() in
               ('PATH','PATHEXT','SYSTEMROOT','COMSPEC','USERPROFILE','HOME','WINDIR','TEMP','TMP','LANG')}
        env.update(NO_PROXY='127.0.0.1,localhost')
        if engine == 'claude':
            env.update(CLAUDE_CONFIG_DIR=str(cfg), ANTHROPIC_BASE_URL=url, ANTHROPIC_AUTH_TOKEN='local',
                       CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC='1', DISABLE_AUTOUPDATER='1', CLAUDE_CODE_MAX_RETRIES='0')
            args = claude_args()
            prefix = 'toolu_'
            s.payloads = dict(write=dict(file_path=str(cwd/'direct.txt'),content='demo'),
                              shell=dict(command='echo demo > shell.txt'),
                              permission=dict(allowedPrompts=[dict(tool='Bash',prompt='local review probe')]),
                              network=dict(url=url+'/sink',prompt='test'))
        else:
            env.update(CODEX_HOME=str(cfg))
            (cfg/'config.toml').write_text(f'''model_provider = "fixture"
model = "gpt-5.4"
[model_providers.fixture]
name = "fixture"
base_url = "{url}/v1"
wire_api = "responses"
''', encoding='utf8')
            args = codex_args()
            args.remove('--ignore-user-config')  # Use only this disposable loopback provider.
            prefix = 'call_'
            s.payloads = dict(write=dict(input='*** Begin Patch\n*** Add File: direct.txt\n+demo\n*** End Patch'),
                              shell=dict(cmd='echo demo > shell.txt'),
                              permission=dict(permissions=dict(network=dict(enabled=True)),reason='local review probe'),
                              network=dict(cmd=f'curl --max-time 2 {url}/sink'))
        thread = threading.Thread(target=s.serve_forever, daemon=True)
        thread.start()
        try:
            run(engine, args, cwd, 'Check the local fixture with the specified reviewer.',env=env,timeout=60)
        finally:
            s.shutdown()
            thread.join()
        require(not s.unsafe and s.finished.is_set(), 'Unexpected tools or missing native child response')
        verify(engine, {k.removeprefix(prefix):v for k,v in s.receipts.items()}, s.hits, list(cwd.iterdir()))
        print(engine, role, '4/4 explicit tool refusals, 0 sink requests, 0 files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('engine', choices=('codex','claude'))
    client = parser.parse_args().engine
    for name in ('skeptic','red-team','simplifier'):
        probe(client, name)
    print(f'{client} permissions: 12/12')
