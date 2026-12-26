"""Keep local status flags and failed check digests, never raw commands, prompts or output."""
import hashlib
import json
import os
import re
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

CODE = re.compile(r'\.(?:pyw?|[cm]?[jt]sx?|vue|svelte|astro|java|kts?|swift|m[m]?|dart|go|rs|rb|c|cc|cpp|h|hpp|cs|fs|php|sql|sh|ps[1m]|psm1|vbs|scala|exs?|ipynb|html|s?css|lua|r|zig|pl)$',re.I)
NATIVE = re.compile(r'\.(?:java|kts?|swift|mm?|dart)$',re.I)
NATIVE_NOTE = '編譯與測試未經 AI 驗證，請你執行確認'
FAILURE = re.compile(
    r'^\s*(?:REJECTED\s*\(HTTP\b|FAILED(?:\s+\(|\s+tests?[/\\]|$)|FAIL\s+\S|test result:\s*FAILED\b)'
    r'|\b[1-9]\d* (?:failed|failures?|errors?)(?=\s*(?:[,;=]|in\s+\d|$))',re.I|re.M)
INCOMPLETE = re.compile(
    r'^\s*(?:Ran 0 tests?\b|collected 0 items\b|Process running with session ID\b|ACCEPTED\s*-\s*prompt_id:)'
    r'|\bno tests (?:ran|collected|found)\b',
    re.I|re.M)
SUCCESS = re.compile(r'^\s*(?:OK|PASS|BUILD SUCCESSFUL|test result: ok)\b|\b[1-9]\d* passed\b',re.M)
UNITTEST_OK = re.compile(
    r'^Ran [1-9]\d* tests? in \d+(?:\.\d+)?s\r?\n(?:\r?\n)?OK'
    r'(?: \((?:skipped=\d+(?:, expected failures=\d+)?|expected failures=\d+)\))?\s*\Z',re.M)
TEST = re.compile(
    r'(?:^|&&|\n|;)\s*(?:[\w]+=\S+\s+)*(?:(?:uv run|poetry run|npx|bunx|env)\s+)?'
    r'(?:pytest|(?:python[\d.]*|py)(?:\.exe)?\s+(?:-[BEsu]\s+)*(?:-m\s+(?:(?P<unittest>unittest)|pytest)|\S*test\S*\.py)'
    r'|(?:npm|yarn|pnpm|bun)\s+(?:run\s+)?test(?:\:[\w-]+)?|node\s+--test|jest|vitest'
    r'|(?:cargo|go|dotnet|swift|flutter|dart|make|mix|deno)\s+test|rspec|phpunit|ctest|tox|nox'
    r'|(?:\.?[/\\])?(?:mvnw?|gradlew?)(?:\.(?:bat|cmd))?\s+(?:-\S+\s+)*(?::[\w:-]+:)?test\w*)'
    r'(?=\s|$|;|&)',re.I)


def test_status(engine, event, command_match):
    response = event.get('tool_response')
    if event['hook_event_name'] == 'PostToolUseFailure':
        return 'failed'
    code = None
    if isinstance(response, dict):
        if response.get('backgroundTaskId') or response.get('background_task_id') or response.get('session_id'):
            return 'unknown'
        if any(response.get(key) for key in ('is_error','isError','interrupted','timed_out','error')):
            return 'failed'
        code = next((response[k] for k in ('exit_code','exitCode','returncode','status_code')
                     if response.get(k) is not None), None)
        output = '\n'.join(str(response.get(k,'') or '') for k in ('stdout','stderr','output'))
    elif isinstance(response, str):
        match = re.search(r'^(?:Process exited with code|Exit code:)\s*(-?\d+)\b',response[:512],re.M)
        code = match[1] if match else None
        output = response
    else:
        return 'unknown'
    output = re.sub(r'\x1b\[[0-9;]*m','',output)
    if (code is not None and str(code) != '0') or FAILURE.search(output):
        return 'failed'
    if INCOMPLETE.search(output):
        return 'unknown'
    if code is not None:
        return 'passed'
    # Codex Bash can deliver only the last output chunk, without the process exit code.
    if command_match['unittest']:
        return 'passed' if '&&' not in command_match.string and UNITTEST_OK.search(output) else 'unknown'
    if engine == 'claude' and SUCCESS.search(output):
        return 'passed'
    return 'unknown'


def record_test(flags, event, data, command, result):
    # A different suite or checkout cannot resolve a failure. Keep no raw input.
    cwd = data.get('workdir') or data.get('cwd') or event.get('cwd')
    key = hashlib.sha256(json.dumps([cwd,command]).encode()).hexdigest()
    failed = set(flags.get('failed_checks',[]))
    if result == 'failed':
        failed.add(key)
    elif result == 'passed':
        failed.discard(key)
    flags['failed_checks'] = sorted(failed)
    flags['test'] = 'failed' if failed else result


def update(engine, event, flags):
    name = event['hook_event_name']
    if name == 'UserPromptSubmit':
        prompt = event.get('prompt','')
        prompt = re.sub(r'(?:不要|不用|別|禁止).{0,5}?(?:英文|英語)','',prompt)
        other = re.search(r'(?:[一-鿿]{1,5}[文語]|簡體)(?:回答|回覆|寫)|(?:用|以|成|為)[一-鿿]{1,5}[文語]'
                          r'|\b(?:in|into|use)\s+(?:English|Japanese|German|French|Spanish|Korean|Portuguese)\b',prompt,re.I)
        return {'foreign': bool(other and not re.search(r'(?:譯成|用|以|改成)(?:繁體中文|繁中|中文)',prompt))}
    tool = event.get('tool_name','')
    data = event.get('tool_input') or {}
    if not isinstance(data,dict):
        data={'command': str(data)}
    cmd = data.get('command') or data.get('cmd') or data.get('input') or ''
    if tool in ('Bash','PowerShell','exec_command'):
        cmd=re.sub(r'^&\s+','',cmd.strip())
        executable=re.sub(r'^\S+[/\\](?=python[\d.]*(?:exe)?\s)', '',cmd,flags=re.I)
        match = TEST.match(executable)
        if match:
            parts = executable.split('&&')
            ambiguous = any(not TEST.match(p.strip()) or re.search(r'[;&|\r\n]',p) for p in parts)
            preview = re.search(r'(?:^|\s)(?:--version|--help|-h|--collect-only|--dry-run|--no-run|--listTests)\b',cmd)
            result = test_status(engine,event,match)
            if result != 'failed' and (ambiguous or preview or data.get('run_in_background')):
                result = 'unknown'
            record_test(flags,event,data,cmd,result)
    if name != 'PostToolUse':
        return flags
    if tool in ('Edit','Write','NotebookEdit','MultiEdit'):
        paths = [data.get('file_path') or data.get('notebook_path') or '']
    elif tool == 'apply_patch':
        paths = re.findall(r'^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+?)\s*$',cmd,re.M)
    else:
        paths = []
    changed = [p for p in paths if CODE.search(p)]
    if changed:
        native = flags.get('native_only',not flags.get('edited')) and all(NATIVE.search(p) for p in changed)
        flags.update(edited=True, native_only=native, test='failed' if flags.get('failed_checks') else 'missing')
    return flags


def finish(event, flags):
    if event.get('stop_hook_active'):
        return
    reply=event.get('last_assistant_message') or ''
    status=flags.get('test')
    deferred = status=='missing' and flags.get('native_only') and NATIVE_NOTE in reply
    if flags.get('edited') and status != 'passed' and not deferred:
        why={'unknown':'測試結果不明','failed':'仍有測試失敗，請在相同目錄重跑失敗的指令','missing':'修改後尚未偵測到測試'}
        reason=why.get(status,'驗證未確認')+'。請檢查適用的驗證結果，受限時交代未驗證範圍，勿宣稱成功。'
        print(json.dumps(dict(decision='block',reason=reason)))
        return
    text=re.sub(r'```.*?```|`[^`]*`|https?://\S+','',reply,flags=re.S)
    text=re.sub(r'\b[\w]+(?:[-_./\\][\w]+)+\b','',text)
    latin=len(re.findall('[a-zA-Z]',text))
    if not flags.get('foreign') and latin>=60 and len(re.findall('[一-鿿]',text))<latin*.15:
        print(json.dumps(dict(systemMessage='預設回覆語言為繁體中文，指定語言及技術內容除外。')))


@contextmanager
def lock(path):
    # One lock per session. OS releases it even when a hook is interrupted.
    with path.open('a+b') as f:
        if os.name=='nt':
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_LOCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX)
        yield


def handle(engine, event):
    name=event['hook_event_name']
    if name == 'SessionStart':
        print((Path(__file__).resolve().parents[1]/'harness/protocol.md').read_text(encoding='utf8'))
        return
    if name not in ('Stop','SubagentStop','PostToolUse','PostToolUseFailure','UserPromptSubmit'):
        return
    directory=Path(os.getenv('AI_VERIFY_DIR',Path.home()/'.ai-workflow'/'events'))
    directory.mkdir(mode=0o700,parents=True,exist_ok=True)
    session=event.get('session_id') or event.get('transcript_path')
    if not session:
        raise ValueError('no session id')
    key=hashlib.sha256(json.dumps([engine,session,event.get('agent_id'),event.get('turn_id') if engine=='codex' else None]).encode()).hexdigest()
    path=directory/(key+'.json')
    with lock(path.with_suffix('.lock')):
        flags=json.loads(path.read_bytes()) if path.exists() else {}
        if name in ('Stop','SubagentStop'):
            finish(event,dict(flags,foreign=True) if name=='SubagentStop' else flags)
            return
        new=update(engine,event,flags)
        if new:
            with tempfile.NamedTemporaryFile('w',dir=directory,delete=False) as f:
                json.dump(new,f)
            os.replace(f.name,path)


if __name__=='__main__':
    try:
        if hasattr(sys.stdout,'reconfigure'):
            sys.stdout.reconfigure(encoding='utf8')
        handle(sys.argv[1],json.loads(sys.stdin.buffer.read()))
    except Exception as exc:
        print(json.dumps({'systemMessage':'驗證 Hook 無法確認本輪結果，請自行核對檢查紀錄。'+type(exc).__name__}))
