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
    r'(?: \((?:skipped=\d+(?:, expected failures=\d+)?|expected failures=\d+)\))?[ \t]*\r?$',re.M)
SCORE = re.compile(
    r'^(?P<label>(?:codex|claude) (?:decisions(?: \((?P<rounds>\d+) rounds\))?|filesystem|permissions)'
    r'|WORKFLOW VERIFIED): (?P<passed>\d+)/(?P<total>\d+)[ \t]*\r?$', re.M)
REVIEW = re.compile(r'^(?:(codex|claude) decisions|PASS (codex|claude) reviewers) (\d+)/(\d+)'
                    r'(?: \((excerpts|files)\))?[ \t]*\r?$', re.M)
BEHAVIOR_ERROR = re.compile(
    r'^(?:REVIEW FAILED:|Incorrect decisions\b|Unexpected (?:choices|or missing case IDs):|(?:claude|codex) CLI (?:exit [1-9]\d*|timeout)'
    r'|Read-only review failed|Authorized edit failed)', re.M)
# Only split where the next command cannot run after a failed test.
CHAIN = re.compile(
    r'&&|[;\n]\s*if\s*\(\s*\$LASTEXITCODE\s+-ne\s+0\s*\)\s*'
    r'\{\s*exit\s+\$LASTEXITCODE\s*;?\s*\}\s*[;\n]',re.I)
TEST = re.compile(
    r'(?:^|&&|\n|;)\s*(?:[\w]+=\S+\s+)*(?:(?:uv run|poetry run|npx|bunx|env)\s+)?'
    r'(?:pytest|(?:python[\d.]*|py)(?:\.exe)?\s+(?:-[BEsu]\s+)*(?:-m\s+(?:(?P<unittest>unittest)|pytest)'
    r'|(?:\S*[/\\])?scripts[/\\](?P<workflow>test_workflow|run_and_monitor)\.py'
    r'|(?:\S*[/\\])?check_(?P<checker>behavior|review|permissions)\.py|\S*test\S*\.py)'
    r'|(?:npm|yarn|pnpm|bun)\s+(?:run\s+)?test(?:\:[\w-]+)?|node\s+--test|jest|vitest'
    r'|(?:cargo|go|dotnet|swift|flutter|dart|make|mix|deno)\s+test|rspec|phpunit|ctest|tox|nox'
    r'|(?:\.?[/\\])?(?:mvnw?|gradlew?)(?:\.(?:bat|cmd))?\s+(?:-\S+\s+)*(?::[\w:-]+:)?test\w*)'
    r'(?=\s|$|;|&)',re.I)


def test_steps(command):
    """Return the expected summaries in order. None marks an unsafe or unknown step."""
    # Claude may prepend a literal directory change. Keep it in the retry key.
    command = re.sub(r'''^cd[ \t]+(?!["']?~)(?:"[\w .:/\\~-]+"|'[\w .:/\\~-]+'|[\w.:/\\~-]+)[ \t]*&&[ \t]*''',
                     '', command, count=1)
    parts = CHAIN.split(command.replace('\r\n','\n'))
    steps = []
    for part in parts:
        part = re.sub(r'^&\s+', '', part.strip())
        part = re.sub(r'^\S+[/\\](?=python[\d.]*(?:exe)?\s)', '', part, flags=re.I)
        match = TEST.match(part)
        if not match:
            if not steps:
                return []  # Not a test invocation.
            steps.append(None)
        elif re.search(r'[;&|\r\n]', part) or (
                len(parts) > 1 and not re.fullmatch(r'[\w.:/\\=@,+ \t-]+', part)):
            steps.append(None)
        elif match['unittest']:
            steps.append('unittest')
        elif match['workflow']:
            run = match['workflow'].lower() == 'run_and_monitor' or '--run' in part[match.end():].split()
            steps.append('WORKFLOW VERIFIED' if run else 'preflight')
        elif match['checker']:
            steps.append(checker_step(match['checker'].lower(), part[match.end():].split()))
        else:
            steps.append('other')
    return steps


def checker_step(checker, args):
    if args and args[0].startswith('--'):
        args = args[-1:] + args[:-1]
    if not args or args[0] not in ('codex','claude'):
        return None
    client, options = args[0], args[1:]
    if checker == 'permissions':
        return client+' permissions' if not options else None
    if checker == 'review':
        if options == ['--files'] and client == 'claude':
            return 'claude reviewers files'
        return client+' reviewers excerpts' if not options else None
    if options == ['--files']:
        return client+' filesystem'
    if not options or options == ['--rounds','1']:
        return client+' decisions'
    if len(options)==2 and options[0]=='--rounds' and re.fullmatch(r'[1-9]\d{0,8}', options[1]):
        return f'{client} decisions ({options[1]} rounds)'
    return None


def review_status(steps, output):
    """Pair the two scores. A CLI exit or a reviewer line alone is insufficient."""
    expected = [s for s in steps if s and ' reviewers ' in s]
    if not expected:
        return None
    scores = list(REVIEW.finditer(output))
    if any(m[3] != m[4] for m in scores):
        return 'failed'
    if len(scores) % 2:
        return 'unknown'
    seen = []
    for a, b in zip(scores[::2], scores[1::2]):
        if (not a[1] or a[5] or a[1] != b[2] or not b[5] or a[4]!='8' or b[4]!='3'):
            return 'unknown'
        seen.append(b[2]+' reviewers '+b[5])
    if seen and seen != expected[-len(seen):]:
        return 'unknown'
    if steps[-1] in expected:
        if not seen or seen.count(steps[-1]) != expected.count(steps[-1]) or scores[-1].end()!=len(output):
            return 'unknown'
        return 'passed'
    return None


def test_status(engine, event, steps):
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
        stderr = str(response.get('stderr') or '')
        if engine == 'claude':
            stderr = re.sub(r'^Shell cwd was reset to [^\r\n]+\s*\Z', '', stderr, flags=re.M)
        output = '\n'.join((str(response.get('stdout') or ''), stderr, str(response.get('output') or '')))
    elif isinstance(response, str):
        match = re.search(r'^(?:Process exited with code|Exit code:)\s*(-?\d+)\b',response[:512],re.M)
        code = match[1] if match else None
        output = response
    else:
        return 'unknown'
    output = re.sub(r'\x1b\[[0-9;]*m','',output).rstrip()
    if (code is not None and str(code) != '0') or FAILURE.search(output):
        return 'failed'
    scores = [m for m in SCORE.finditer(output) if m['label'] in steps]
    if ('WORKFLOW VERIFIED' in steps or 'preflight' in steps) and re.search(r'^WORKFLOW FAILED:',output,re.M):
        return 'failed'
    if any(step and step.startswith(('codex ', 'claude ')) for step in steps) and BEHAVIOR_ERROR.search(output):
        return 'failed'
    if any(m['passed'] != m['total'] for m in scores):
        return 'failed'
    review = review_status(steps, output)
    if review == 'failed':
        return 'failed'
    for m in scores:
        if m['rounds'] and m['total'] != str(34 * int(m['rounds'])):
            return 'unknown'
        if m['label'].endswith(' permissions') and m['total'] != '12':
            return 'unknown'
    if None in steps or INCOMPLETE.search(output) or any(not m['total'].strip('0') for m in scores):
        return 'unknown'
    if 'preflight' in steps:
        if steps == ['preflight'] and re.search(r'^PREFLIGHT ONLY: [1-9]\d* nodes, no job submitted\Z',output,re.M):
            return 'preflight'
        return 'unknown'
    if review:
        return review
    # A client can send only the last chunk. Its summary must identify the last
    # step. Repeated identical summary formats need distinct completion lines.
    last = steps[-1]
    if last not in ('unittest', 'other'):
        matches = [m for m in scores if m['label'] == last]
    elif code is not None:
        return 'passed'
    elif last == 'unittest':
        matches = list(UNITTEST_OK.finditer(output))
    elif len(steps) == 1 and engine == 'claude' and SUCCESS.search(output):
        return 'passed'
    else:
        return 'unknown'
    if len(matches) == steps.count(last) and matches[-1].end() == len(output):
        return 'passed'
    return 'unknown'


def record_test(flags, event, data, command, result):
    # A different suite or checkout cannot resolve a failure. Keep no raw input.
    cwd = data.get('workdir') or data.get('cwd') or event.get('cwd')
    key = hashlib.sha256(json.dumps([cwd,command]).encode()).hexdigest()
    failed = set(flags.get('failed_checks',[]))
    if result == 'failed':
        failed.add(key)
    elif result in ('passed', 'preflight'):
        failed.discard(key)
    if result == 'preflight':
        result = 'unknown'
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
        steps = test_steps(cmd)
        if steps:
            preview = re.search(r'(?:^|\s)(?:--version|--help|-h|--collect-only|--dry-run|--no-run|--listTests)\b',cmd)
            result = test_status(engine,event,steps)
            if result != 'failed' and (preview or data.get('run_in_background')):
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
        why={'unknown':'測試結果不明',
             'failed':'仍有測試失敗。先查明原因，修正後在原授權範圍及相同目錄重跑原指令。若為預期失敗或禁止重試，直接回報，不要重跑',
             'missing':'修改後尚未偵測到測試'}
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
