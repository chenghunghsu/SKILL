import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Install(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix='ai home ')
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.cfg=self.home/'.claude/settings.json'
        self.cfg.parent.mkdir()
        self.before=b'{"model":"keep-local","hooks":{"Stop":[{"hooks":[{"type":"command","command":"local-only"}]}]}}'
        self.cfg.write_bytes(self.before)
        self.tool=ROOT/'scripts'/'install.py'

    def run_tool(self, *options, ok=True, script=None):
        entry=script or self.tool
        self.assertTrue(entry.is_file(),'no installer or doctor')
        result=subprocess.run([sys.executable,'-B',str(entry),'--home',str(self.home),*options],
                              capture_output=True, timeout=30)
        self.assertEqual(result.returncode==0,ok,(result.stdout,result.stderr))
        return result.stdout

    def test_preview_does_not_install(self):
        self.run_tool()
        self.assertFalse((self.home/'.codex').exists())
        self.assertEqual(self.cfg.read_bytes(),self.before)

    def test_preserve_local_and_deduplicate(self):
        self.run_tool('--apply')
        self.run_tool('--apply')
        doc=json.loads(self.cfg.read_bytes())
        self.assertEqual(doc['model'],'keep-local')
        self.assertEqual(len(doc['hooks']['Stop']),2)
        self.assertIn('local-only',str(doc['hooks']))
        for client in ('.agents','.claude'):
            for name in ('adversarial-review','system-development-flow','test-code-cleanup','rae'):
                p=self.home/client/'skills'/name/'SKILL.md'
                self.assertTrue(p.samefile(ROOT/'skills'/name/'SKILL.md'))
        self.run_tool(script=ROOT/'scripts/doctor.py')
        self.run_tool('--apply',script=ROOT/'scripts/rollback.py')
        self.assertEqual(self.cfg.read_bytes(),self.before)
        self.assertFalse((self.home/'.codex/AGENTS.md').exists())
        for client in ('.agents','.claude'):
            self.assertFalse(os.path.lexists(self.home/client/'skills/rae'))
        self.assertTrue((ROOT/'skills/rae/SKILL.md').is_file())

    def test_conflicting_skill_never_replaced(self):
        conflict=self.home/'.agents/skills/test-code-cleanup/SKILL.md'
        conflict.parent.mkdir(parents=True)
        conflict.write_text('custom version')
        self.run_tool('--apply',ok=False)
        self.assertEqual(conflict.read_text(),'custom version')
        self.assertEqual(self.cfg.read_bytes(),self.before)

    def test_corrupt_settings_abort_before_change(self):
        self.cfg.write_bytes(b'{bad')
        self.run_tool('--apply',ok=False)
        self.assertFalse((self.home/'.codex/AGENTS.md').exists())

    def test_unmanaged_rules_need_migration(self):
        target=self.home/'.claude/CLAUDE.md'
        target.write_bytes(b'custom')
        self.run_tool('--apply',ok=False)
        self.assertEqual(target.read_bytes(),b'custom')

    def test_modified_rules_stop_install_and_rollback(self):
        self.run_tool('--apply')
        p=self.home/'.claude/CLAUDE.md'
        p.write_bytes(b'manual edit')
        self.run_tool('--apply',ok=False)
        self.run_tool('--apply',script=ROOT/'scripts/rollback.py',ok=False)
        self.assertEqual(p.read_bytes(),b'manual edit')

    def test_doctor_flags_broken_configuration(self):
        self.run_tool('--apply')
        self.cfg.write_bytes(b'{}')
        self.run_tool(script=ROOT/'scripts/doctor.py',ok=False)

    def test_resume_interrupted_recovery(self):
        self.run_tool('--apply')
        self.cfg.write_bytes(self.before)
        self.run_tool('--apply',script=ROOT/'scripts/rollback.py')
        self.assertEqual(self.cfg.read_bytes(),self.before)

    def test_conflicting_local_settings_preserved_on_adopt(self):
        target=self.home/'.claude/CLAUDE.md'
        target.write_bytes(b'previous')
        self.run_tool('--apply','--adopt')
        self.assertEqual(json.loads(self.cfg.read_bytes())['model'],'keep-local')
        self.run_tool('--apply',script=ROOT/'scripts/rollback.py')
        self.assertEqual(target.read_bytes(),b'previous')
