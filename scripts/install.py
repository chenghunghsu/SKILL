"""Preview by default. Explicit adoption is only for the first verified migration."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime

from render_rules import ROOT, MANIFEST, ENTRIES, CONFIG, render

WIN=os.name=='nt'
LEGACY={
    'bash ~/Program/SKILL-fable/fable/hooks/inject_protocol.sh',
    'bash ~/Program/SKILL-fable/fable/hooks/prompt_nudge.sh',
    'python3 ~/Program/SKILL-fable/fable/hooks/verify_gate.py',
    'python3 ~/.claude/hooks/lang_gate.py',
}


def require(condition,message):
    if not condition:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()


def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        temp=Path(f.name)
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        if path.is_file():
            shutil.copymode(path,temp)
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)


def is_link(p):
    return p.is_symlink() or (WIN and os.path.isjunction(p))


def target(p):
    return os.readlink(p).removeprefix('\\\\?\\')


def fingerprint(p):
    if is_link(p):
        return 'link:'+target(p)
    if p.is_file():
        return 'file:'+hashlib.sha256(p.read_bytes()).hexdigest()
    require(not p.exists(),'directory collision: '+str(p))
    return None


def set_link(p,to):
    p.parent.mkdir(parents=True,exist_ok=True)
    if WIN:
        subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',
                        "$ErrorActionPreference='Stop'; New-Item -ItemType Junction -Path $env:WF_LINK -Target $env:WF_TARGET | Out-Null"],
                       env=dict(os.environ,WF_LINK=str(p),WF_TARGET=str(to)),check=True,timeout=30)
    else:
        p.symlink_to(to,target_is_directory=True)


def remove_single(p):
    if WIN and os.path.isjunction(p):
        p.rmdir()  # removes only the reparse point
    elif p.is_symlink() or p.is_file():
        p.unlink()
    else:
        require(not p.exists(),f'will not remove directory {p}')


def command(engine):
    parts=[sys.executable,'-B',str(ROOT/'hooks/gate.py'),engine]
    if WIN:
        # Codex and Claude can invoke a shell on Windows. Use forward slashes.
        return ' '.join('"'+s.replace('\\','/')+'"' if ' ' in s or i==2 else s.replace('\\','/') for i,s in enumerate(parts))
    return shlex.join(parts)


def registrations(engine):
    events=['SessionStart','UserPromptSubmit','PostToolUse','Stop','SubagentStop']
    if engine=='claude':
        events.append('PostToolUseFailure')
    for event in events:
        group={'hooks':[{'type':'command','command':command(engine),'timeout':15}]}
        if event in ('PostToolUse','PostToolUseFailure'):
            group['matcher']='^(Bash|PowerShell|Edit|Write|NotebookEdit|MultiEdit|apply_patch|exec_command)$'
        yield event,group


def with_hooks(home,engine,previous,adopt):
    path=home/CONFIG[engine]
    require(not is_link(path),'settings link needs manual review')
    raw=path.read_bytes() if path.is_file() else None
    original='file:'+hashlib.sha256(raw).hexdigest() if raw is not None else None
    doc=json.loads(raw) if raw is not None else {}
    hooks=doc.setdefault('hooks',{})
    obsolete={command(engine)}
    if previous:
        obsolete.add(previous)
    if adopt:
        obsolete.update(LEGACY)
        obsolete.add('python3 '+chr(39)+str(home/'.codex/hooks/lang_gate.py')+chr(39))
    for name,group in registrations(engine):
        kept=[]
        for g in hooks.get(name,[]):
            if 'hooks' not in g:
                kept.append(g)
                continue
            other=[x for x in g['hooks'] if x.get('command') not in obsolete]
            if other:
                kept.append(dict(g,hooks=other))
        hooks[name]=kept+[group]
    return encoded(doc), original


def checked(home,rel):
    require(not Path(rel).is_absolute() and '..' not in Path(rel).parts,'bad target')
    p=home/rel
    require(p.parent.resolve().is_relative_to(home),'target parent outside home '+rel)
    return p


def plan(home,adopt=False):
    state=home/'.ai-workflow/installed.json'
    require(not is_link(state),'unexpected state link')
    prev=json.loads(state.read_bytes()) if state.is_file() else {}
    old=prev.get('files',{})
    changes={}
    def add(rel,data,kind='file',expected=...):
        p=checked(home,rel)
        before=fingerprint(p)
        require(expected is ... or before==expected,'concurrent change to '+rel)
        after=('file:'+hashlib.sha256(data).hexdigest() if kind=='file'
               else ('link:'+str(data) if kind=='link' else None))
        if before==after:
            return
        if kind=='file':
            require(not is_link(p),'unmanaged file link '+rel)
            if rel not in CONFIG.values() and rel!='.ai-workflow/installed.json' and before:
                require((not prev and adopt) or old.get(rel)==before,'local changes: '+rel)
        else:
            if before:
                require(is_link(p),'real directory or file preserved: '+rel)
                original=Path(target(p))
                if not original.is_absolute():
                    original=p.parent/original
                expected=(ROOT/p.name).resolve()
                known=original.resolve()==expected or original.resolve()==(ROOT.parent/'SKILL-fable'/p.name).resolve()
                require((adopt and known) or old.get(rel)==before,'unmanaged link: '+rel)
        changes[rel]=(kind,data,before,after)

    required={}
    for eng,rel in ENTRIES.items():
        content=render(home,eng)
        add(rel,content)
        required[rel]='file:'+hashlib.sha256(content).hexdigest()
        for name in MANIFEST['agents']:
            filename=name+('.toml' if eng=='codex' else '.md')
            file_rel='.'+eng+'/agents/'+filename
            data=(ROOT/'agents'/eng/filename).read_bytes()
            add(file_rel,data)
            required[file_rel]='file:'+hashlib.sha256(data).hexdigest()
        settings, original=with_hooks(home,eng,prev.get('commands',{}).get(eng),adopt)
        add(CONFIG[eng],settings,expected=original)

    for name in MANIFEST['skills']:
        dest=ROOT/'skills'/name
        require((dest/'SKILL.md').is_file(),'missing '+name)
        for loc in ('.agents','.claude'):
            rel=loc+'/skills/'+name
            add(rel,dest,'link')
            required[rel]='link:'+str(dest)
        old_rel='.codex/skills/'+name
        if fingerprint(checked(home,old_rel)):
            add(old_rel,None,'absent')

    # External skills are kept as independent local installations.
    for name in MANIFEST['external']:
        dest=home/'.ai-workflow/external'/name
        if (dest/'SKILL.md').is_file():
            for loc in ('.agents','.claude'):
                rel=loc+'/skills/'+name
                add(rel,dest,'link')
                required[rel]='link:'+str(dest)
    installed={'version':(ROOT/'VERSION').read_text().strip(),'root':str(ROOT),
               'commands':{e:command(e) for e in ENTRIES},'files':required}
    add('.ai-workflow/installed.json',encoded(installed))
    return changes


@contextmanager
def exclusive(home):
    directory=home/'.ai-workflow'
    require(not is_link(directory),'unexpected workflow link')
    directory.mkdir(mode=0o700,exist_ok=True)
    for sub in ('install.lock','transactions'):
        require(not is_link(directory/sub),'unexpected link '+sub)
    with (directory/'install.lock').open('a+b') as f:
        if WIN:
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield


def restore(home,snapshot,rows,force_partial=False):
    for row in rows:
        path=checked(home,row['rel'])
        allowed=[row['before'],row['after']]
        if force_partial or (row['before'] or '').startswith('link:'):
            allowed.append(None)
        require(fingerprint(path) in allowed,'changed since install: '+row['rel'])
        if (row['before'] or '').startswith('link:') and not force_partial:
            require((path.parent/row['before'][5:]).is_dir(),'restore previous Git checkout first: '+row['rel'])
        if row['before'] and row['before'].startswith('file:'):
            require(fingerprint(snapshot/row['rel'])==row['before'],'backup mismatch')
    for row in reversed(rows):
        p=checked(home,row['rel'])
        before=row['before']
        if fingerprint(p)==before:
            continue
        require(fingerprint(p) in (None,row['after']),'concurrent local change: '+row['rel'])
        if before and before.startswith('file:'):
            atomic(p,(snapshot/row['rel']).read_bytes())
        else:
            remove_single(p)
            if before:
                if WIN and row.get('was_symlink'):
                    p.symlink_to(before[5:],target_is_directory=True)
                else:
                    set_link(p,before[5:])
        require(fingerprint(p)==before,'restore failed '+row['rel'])


def apply(home,adopt=False):
    with exclusive(home):
        changes=plan(home,adopt)
        if not changes:
            print('No changes')
            return
        name=datetime.now().strftime('%Y%m%d-%H%M%S-')+uuid.uuid4().hex[:8]
        snap=home/'.ai-workflow/transactions'/name
        snap.mkdir(parents=True,mode=0o700)
        entries=[]
        for rel,(kind,data,before,after) in changes.items():
            p=checked(home,rel)
            if before and before.startswith('file:'):
                atomic(snap/rel,p.read_bytes())
                require(fingerprint(snap/rel)==before,'changed during backup')
            entries.append(dict(rel=rel,before=before,after=after,was_symlink=p.is_symlink()))
        atomic(snap/'changes.json',encoded(entries))
        done=[]
        try:
            for row in entries:
                rel=row['rel']
                p=checked(home,rel)
                kind,data,before,after=changes[rel]
                require(fingerprint(p)==before,'concurrent edit '+rel)
                done.append(row)
                if kind=='file':
                    atomic(p,data)
                else:
                    remove_single(p)
                    if kind=='link':
                        set_link(p,data)
                require(fingerprint(p)==after,'failed to install '+rel)
            require(not plan(home),'installation did not converge')
            atomic(snap/'complete',b'ok')
        except BaseException:
            restore(home,snap,done,True)
            (snap/'rolled-back').touch()
            raise
        print('Installed',len(done),'entries. Recovery:',snap)


def args(description,adopt=False):
    parser=argparse.ArgumentParser(description=description)
    parser.add_argument('--home',type=Path,default=Path.home())
    parser.add_argument('--apply',action='store_true')
    if adopt:
        parser.add_argument('--adopt',action='store_true',help='explicit first migration of backed up rules')
    return parser.parse_args()


def main():
    a=args('Preview or install managed instructions',True)
    home=a.home.resolve()
    if a.apply:
        apply(home,a.adopt)
    else:
        for rel in plan(home,a.adopt):
            print('Would update',rel)


if __name__=='__main__':
    main()
