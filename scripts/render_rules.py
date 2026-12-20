"""Build both instruction files from public sources and a private local overlay."""
import json
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MANIFEST=json.loads((ROOT/'config/manifest.json').read_bytes())
SYSTEM='windows' if os.name=='nt' else 'macos'
MARK='<!-- AI workflow generated'
ENTRIES={'codex':'.codex/AGENTS.md','claude':'.claude/CLAUDE.md'}
CONFIG={'codex':'.codex/hooks.json','claude':'.claude/settings.json'}


def render(home, engine, system=SYSTEM):
    overlay=home/'.ai-workflow/local.json'
    extra=json.loads(overlay.read_bytes()) if overlay.is_file() else {}
    if not isinstance(extra,dict) or set(extra)-{'common','claude','codex'}:
        raise ValueError('unknown local settings')
    version=(ROOT/'VERSION').read_text().strip()
    sections=[f'{MARK} {version} | edit rules/ or ~/.ai-workflow/local.json -->']
    sections.extend((ROOT/'rules'/(k+'.md')).read_text(encoding='utf8').strip()
                    for k in ('core',engine,system))
    for key in ('common',engine):
        value=extra.get(key,'').strip()
        if value:
            sections.append(value)
    return ('\n\n'.join(sections)+'\n').encode('utf8')
