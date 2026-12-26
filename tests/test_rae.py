"""First phase is a shared, instruction-only skill. No model or service is needed."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'skills' / 'rae'


class Rae(unittest.TestCase):
    def test_one_managed_source(self):
        manifest = json.loads((ROOT / 'config/manifest.json').read_bytes())
        self.assertEqual(manifest['skills'].count('rae'), 1)
        self.assertNotIn('rae', manifest['external'])

    def test_instruction_only_package(self):
        # Enforce the small shared subset. No pre-approved tools, hooks or dynamic context.
        entry = SKILL / 'SKILL.md'
        self.assertTrue(entry.is_file())
        source = entry.read_text(encoding='utf-8')
        self.assertRegex(source, r'\A---\nname: rae\ndescription: [^\n]+\n---\n')
        self.assertIn('](references/security.md)', source)
        expected = {'SKILL.md', 'references/security.md'}
        self.assertEqual({p.relative_to(SKILL).as_posix()
                          for p in SKILL.rglob('*') if p.is_file()}, expected)
        for name in expected:
            path = SKILL / name
            self.assertEqual(path.resolve(), path)
            text = path.read_text(encoding='utf-8')
            self.assertNotRegex(text, re.compile(r'!\s*`|^\s*!\s*\S', re.MULTILINE))
            self.assertNotIn('$ARGUMENTS', text)
