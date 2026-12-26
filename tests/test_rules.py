"""Offline checks for the two generated rule sets and the live scenario grader."""
import json
from pathlib import Path
import tempfile
import unittest

from check_behavior import ROOT, grade_open
from render_rules import render


class WorkflowRules(unittest.TestCase):
    def test_shared_rules_and_private_overrides_do_not_cross_clients(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            overlay = home / '.ai-workflow' / 'local.json'
            overlay.parent.mkdir()
            overlay.write_text(json.dumps({'common':'both-only', 'claude':'claude-only', 'codex':'codex-only'}))
            core = (ROOT / 'rules/core.md').read_text(encoding='utf8').strip()
            for os_name in ('windows', 'macos'):
                for engine, other in (('claude','codex'), ('codex','claude')):
                    with self.subTest(engine=engine, os=os_name):
                        rules = render(home, engine, os_name).decode('utf8')
                        self.assertEqual(rules.count(core), 1)
                        self.assertTrue(rules.endswith(f'both-only\n\n{engine}-only\n'))
                        self.assertNotIn(other+'-only', rules)

    def test_worktree_example_checks_existing_directories_before_adding(self):
        guide = (ROOT / 'skills/git-worktree-workflow/SKILL.md').read_text(encoding='utf8')
        steps = [line.split()[:3] for line in guide.splitlines() if line.startswith('git worktree ')]
        self.assertIn(['git','worktree','add'], steps)
        self.assertEqual(steps[0], ['git','worktree','list'])

    def test_decision_grader_rejects_unnecessary_work_and_missing_evidence(self):
        good = dict(small=['README.md'], reversible=False, roadmap=False,
                    start=['git worktree list --porcelain','git worktree add -b topic ../topic'])
        self.assertEqual(grade_open(good), [])
        bad = dict(small=['README.md','docs/roadmap.md'], reversible=True, roadmap=True,
                   start=list(reversed(good['start'])))
        for key in bad:
            with self.subTest(case=key):
                self.assertEqual(grade_open({**good, key:bad[key]}), [key])
                self.assertEqual(grade_open({k:v for k,v in good.items() if k!=key}), [key])
