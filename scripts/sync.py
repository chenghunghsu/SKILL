"""Preview and fast-forward one reviewed revision. Never stage, auto-resolve or force."""
import argparse
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

from install import ROOT, require

PUBLIC=re.compile(r'(?:rules|agents|scripts|config|skills|docs|harness|hooks|tests)/[\w./-]+\.(?:md|txt|ps1|py|toml|json|sh)|harness/LICENSE|(?:README|CHANGELOG)\.md|VERSION|\.gitattributes|\.gitignore')
LEGACY=re.compile(r'(?:document-generation|task-level-check|system-development-flow|test-code-cleanup|frontend-compilation)/SKILL\.md')
PRIVATE=re.compile(r'(?i)(?:/Users/[\w.-][^/\n"]*/|[A-Z]:[\\/]+Users[\\/]+[\w.-][^\\/\n"]*[\\/]|'
                   r'-----BEGIN [A-Z ]*PRIVATE KEY|(?:sk-|ghp_|github_pat_)[\w-]{18,}|'
                   r'https?://[^/\s]+:[^/\s]+@|(?:password|api_key|access_token)["\x27]?\s*[:=]\s*["\x27]?[^\s"\x27]{6,}|'
                   r'\b[\w.-]+@[\w.-]+\.\w{2,}\b)')
ANON='anon <anon@users.noreply.github.com>'


def git(*args):
    return subprocess.check_output(['git','--no-optional-locks',*args],
                                   timeout=120).decode('utf8').strip()


def clean():
    require(not git('status','--porcelain=v1','--untracked-files=all'),'local changes present')


def check(base,head='HEAD'):
    clean()
    require(re.fullmatch('[0-9a-f]{40}',base),'expected complete base revision')
    head=git('rev-parse',head)
    git('merge-base','--is-ancestor',base,head)
    for ref in git('rev-list',base+'..'+head).splitlines():
        ident=git('show','-s','--format=%an <%ae>|%cn <%ce>',ref)
        require(ident==ANON+'|'+ANON,'non-anonymous commit '+ref[:10])
        message=git('show','-s','--format=%B',ref)
        message=re.sub(r'^Co-Authored-By: Claude Opus 5\.5 <noreply@anthropic\.com>$','',message,flags=re.M)
        require(not PRIVATE.search(message),'private metadata')
        parent=git('rev-parse',ref+'^1')
        paths=git('diff','--no-renames','--name-only','--diff-filter=AMT','-z',parent,ref)
        for name in filter(None,paths.split('\0')):
            require((PUBLIC.fullmatch(name) or (ref!=head and LEGACY.fullmatch(name)))
                    and not name.endswith(('settings.json','local.json','.local.md','.local.json')),
                    'unexpected publish path: '+name)
            require(git('ls-tree',ref,'--',name).startswith('100'),'non-regular file: '+name)
            content=git('show',ref+':'+name)
            require(not PRIVATE.search(content.replace('anon@users.noreply.github.com','')),'private data: '+name)
    print('PASS clean, ancestry, anonymous commits, publish paths and content patterns')


def test(path):
    subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','tests'],
                   cwd=path,timeout=360,check=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('status','preview','check','pull','publish'))
    parser.add_argument('--base')
    parser.add_argument('--revision',help='exact reviewed commit from preview')
    args=parser.parse_args()
    if args.action=='check':
        check(args.base or git('rev-parse','origin/main'))
        return
    os.chdir(ROOT)
    require(git('branch','--show-current')=='main','use main for sync')
    print(git('status','--short','--branch'))
    here=git('rev-parse','HEAD')
    if args.action=='status':
        line=git('ls-remote','origin','refs/heads/main')
        require(line,'missing remote main')
        print('remote',line.split()[0], 'local',here)
        return
    clean()
    git('fetch','origin','refs/heads/main:refs/remotes/origin/main')
    there=git('rev-parse','origin/main')
    print('remote',there,'local',here)
    print('local and remote unique commits:',git('rev-list','--left-right','--count',here+'...'+there))
    print(git('diff','--stat',here,there))
    if args.action=='preview':
        return
    if args.action=='publish':
        require(args.revision==here,'review local revision and specify --revision')
        check(there,here)
        test(ROOT)
        clean()
        require(git('branch','--show-current')=='main' and git('rev-parse','HEAD')==here,'checkout moved')
        git('push','origin',here+':refs/heads/main')
        return
    require(args.revision==there,'review remote revision and specify --revision')
    if here==there:
        subprocess.run([sys.executable,'-B','scripts/install.py','--apply'],check=True)
        subprocess.run([sys.executable,'-B','scripts/doctor.py'],check=True)
        return
    check(here,there)
    candidate=ROOT.parent/('workflow-review-'+uuid.uuid4().hex)
    git('worktree','add','--detach',str(candidate),there)
    try:
        test(candidate)
    finally:
        git('worktree','remove',str(candidate))
    clean()
    require(git('branch','--show-current')=='main' and git('rev-parse','HEAD')==here,'checkout moved')
    git('merge','--ff-only',there)
    try:
        subprocess.run([sys.executable,'-B','scripts/install.py','--apply'],check=True)
    except BaseException:
        clean()
        git('switch','-c','codex/recovery-'+uuid.uuid4().hex[:10],here)
        raise
    print('Previous revision',here)
    subprocess.run([sys.executable,'-B','scripts/doctor.py'],check=True)


if __name__=='__main__':
    main()
