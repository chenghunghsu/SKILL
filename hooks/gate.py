"""Small, local event adapter. Keep flags only, never prompts, commands or output."""
import hashlib
import json
import os
import re
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

CODE = re.compile(r'\.(?:pyw?|[cm]?[jt]sx?|vue|svelte|astro|java|kts?|swift|m[m]?|dart|go|rs|rb|c|cc|cpp|h|hpp|cs|fs|php|sql|sh|ps[1m]|psm1|vbs|scala|exs?|ipynb|html|s?css|lua|r|zig|pl)$',re.I)
TEST = re.compile(
    r'(?:^|&&|\n|;)\s*(?:[\w]+=\S+\s+)*(?:(?:uv run|poetry run|npx|bunx|env)\s+)?'
    r'(?:pytest|(?:python[\d.]*|py)(?:\.exe)?\s+(?:-[BEsu]\s+)*(?:-m\s+(?:unittest|pytest)|\S*test\S*\.py)'
    r'|(?:npm|yarn|pnpm|bun)\s+(?:run\s+)?test(?:\:[\w-]+)?|node\s+--test|jest|vitest'
    r'|(?:cargo|go|dotnet|swift|flutter|dart|make|mix|deno)\s+test|rspec|phpunit|ctest|tox|nox'
    r'|(?:\.?[/\\])?(?:mvnw?|gradlew?)(?:\.(?:bat|cmd))?\s+(?:-\S+\s+)*(?::[\w:-]+:)?test\w*)'
    r'(?=\s|$|;|&)',re.I)


def test_status(engine, event):
    response = event.get('tool_response')
    if event['hook_event_name'] == 'PostToolUseFailure':
        return 'failed'
    if isinstance(response, dict):
        if response.get('backgroundTaskId') or response.get('background_task_id') or response.get('session_id'):
            return 'unknown'
        if any(response.get(key) for key in ('is_error','isError','interrupted','timed_out','error')):
            return 'failed'
        for key in ('exit_code','exitCode','returncode','status_code'):
            if response.get(key) is not None:
                return 'passed' if str(response[key]) == '0' else 'failed'
        if engine == 'claude' and 'stdout' in response:
            return 'passed'
    if isinstance(response, str):
        match = re.search(r'^(?:Process exited with code|Exit code:)\s*(-?\d+)\b',response[:512],re.M)
        if match:
            return 'passed' if match[1]=='0' else 'failed'
    return 'unknown'


def update(engine, event, flags):
    name = event['hook_event_name']
    if name == 'UserPromptSubmit':
        prompt = event.get('prompt','')
        negated = re.search(r'(不要|不用|別|禁止).{0,5}(英文|英語)|(?:譯成|用|以|改成)(?:繁體中文|繁中)',prompt)
        other = re.search(r'(英文|英語|日文|日語|韓文|法文|德文|簡體|西班牙文)(?:回答|回覆|寫)|(?:用|以|成|使用|寫).{0,4}(?:英|日|韓|法|德|西班牙)(?:文|語)|(?:in|into|use)\s+(?:English|Japanese|German|French|Spanish|Korean)',prompt,re.I)
        return {'foreign': bool(other and not negated)}
    tool = event.get('tool_name','')
    data = event.get('tool_input') or {}
    if not isinstance(data,dict):
        data={'command': str(data)}
    cmd = data.get('command') or data.get('cmd') or data.get('input') or ''
    if tool in ('Bash','PowerShell','exec_command'):
        cmd=re.sub(r'^&\s+','',cmd.strip())
        cmd=re.sub(r'^\S+[/\\](?=python[\d.]*(?:exe)?\s)', '',cmd,flags=re.I)
        if TEST.match(cmd):
            ambiguous = re.search(r'[;&|\r\n]|(?:^|\s)(?:--version|--help|-h|--collect-only|--dry-run|--no-run|--listTests)\b',cmd)
            flags['test'] = 'unknown' if ambiguous or data.get('run_in_background') else test_status(engine,event)
    if name != 'PostToolUse':
        return flags
    if tool in ('Edit','Write','NotebookEdit','MultiEdit'):
        paths = [data.get('file_path') or data.get('notebook_path') or '']
    elif tool == 'apply_patch':
        paths = re.findall(r'^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+?)\s*$',cmd,re.M)
    else:
        paths = []
    if any(CODE.search(path) for path in paths):
        flags.update(edited=True, test='missing')
    return flags


def finish(event, flags):
    if event.get('stop_hook_active'):
        return
    reasons=[]
    if flags.get('edited') and flags.get('test') != 'passed':
        why={'unknown':'測試結果不明','failed':'測試失敗','missing':'修改後尚未偵測到測試'}
        reasons.append(why.get(flags.get('test'),'驗證未確認')+'。請執行適用的驗證並檢查結果。若受原生建置例外或環境限制，請交代已驗證範圍，勿宣稱測試成功。')
    reply=event.get('last_assistant_message') or ''
    text=re.sub(r'```.*?```|`[^`]*`|https?://\S+','',reply,flags=re.S)
    latin=len(re.findall('[a-zA-Z]',text))
    if not flags.get('foreign') and latin>=60 and len(re.findall('[一-鿿]',text))<latin*.15:
        reasons.append('若使用者未指定其他語言，請以繁體中文回覆，技術內容維持原樣。')
    if reasons:
        print(json.dumps(dict(decision='block',reason=' '.join(reasons))))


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
