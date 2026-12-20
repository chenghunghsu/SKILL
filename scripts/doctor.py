"""Check active registrations, content and duplicate sources without starting an agent."""
import argparse
import json
import os
import re
import shutil
import sys
import subprocess
from pathlib import Path

from install import CONFIG, ENTRIES, MANIFEST, ROOT, fingerprint, plan, registrations, require


def inspect(home,verbose=True):
    diff=plan(home)
    require(not diff,'drift: '+', '.join(diff))
    for app,conf in CONFIG.items():
        config=json.loads((home/conf).read_bytes())
        for event,expected in registrations(app):
            matches=[x for x in config['hooks'][event] if x==expected]
            require(len(matches)==1,f'{app} {event} registration mismatch')
        if verbose:
            print('PASS',app,'rules, three agents and hook registrations')
    for name in MANIFEST['skills']:
        target=ROOT/'skills'/name/'SKILL.md'
        content=target.read_text(encoding='utf8')
        require(content.splitlines()[1]=='name: '+name,'skill metadata mismatch: '+name)
        for link in re.findall(r'\]\((references/[^)]+)\)',content):
            require((target.parent/link).is_file(),'missing reference: '+link)
        for base in ['.agents','.claude']:
            p=home/base/'skills'/name/'SKILL.md'
            require(p.is_file() and p.samefile(target),'broken or mismatched link '+name)
    require((ROOT/'hooks/gate.py').is_file() and (ROOT/'harness/protocol.md').is_file(),'missing hook files')
    if verbose:
        print('PASS',len(MANIFEST['skills']),'shared skills x 2')
        if home==Path.home().resolve() and (ROOT/'.git').exists():
            def git(*args):
                return subprocess.check_output(['git','--no-optional-locks','-C',str(ROOT),*args],
                      env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='never'),
                      timeout=8,stderr=subprocess.DEVNULL).decode().strip()
            try:
                current=git('rev-parse','HEAD')
                dirty=bool(git('status','--porcelain'))
                print('Git', current[:10], 'local edits' if dirty else 'clean')
                remote=git('ls-remote','origin','refs/heads/main').split()[0]
                print('Git main',remote[:10], 'current' if current==remote else 'differs, run sync.py preview')
            except (subprocess.SubprocessError,OSError,IndexError):
                print('WARN remote check unavailable, local verification continues')
        for engine in ENTRIES:
            folder=home/('.'+engine)
            if (folder/'AGENTS.override.md').exists():
                print('WARN global override present',engine)
            installed=list((folder/'plugins/cache').glob('*/superpowers/*/skills/brainstorming/SKILL.md'))
            versions=sorted({p.parents[2].name for p in installed})
            print('Superpowers cache',engine, versions or 'not found')
        if not shutil.which('chub') and not Path('/opt/homebrew/bin/chub').is_file():
            print('WARN optional chub unavailable. Use vendor documentation.')
        synced={p.parent.name for p in (home/'.agents/skills/synced').glob('**/SKILL.md')}
        plugins={p.parent.name for p in (home/'.codex/plugins/cache').glob('**/SKILL.md')}
        if synced & plugins:
            print('WARN same-name synced/cache entries (not proof of activation):',len(synced & plugins))
        print('INFO: confirm Codex hook trust via /hooks. Model and OS permissions remain local.')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--home',type=Path,default=Path.home())
    try:
        inspect(parser.parse_args().home.resolve())
    except Exception as err:
        sys.exit('CHECK FAILED: '+str(err))
