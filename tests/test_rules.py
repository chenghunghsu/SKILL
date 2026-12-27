"""Offline checks for the two generated rule sets and the live scenario grader."""
import json
from pathlib import Path
import tempfile
import unittest

from check_behavior import ROOT, grade_open
from render_rules import render


class WorkflowRules(unittest.TestCase):
    def test_schema_rejects_unstructured_fallback_and_does_not_encode_the_answers(self):
        import check_behavior as cb
        self.assertTrue(hasattr(cb, 'choice_schema'))
        schema = cb.choice_schema(['inspect','plan'])
        self.assertEqual(set(schema['required']), {'inspect','plan'})
        self.assertIs(schema['additionalProperties'], False)
        for field in schema['properties'].values():
            self.assertEqual(set(field['enum']), {'A','B'})
        plain = {'result':'{"inspect":"B","plan":"A"}'}
        with self.assertRaises(SystemExit):
            cb.claude_reply(plain, schema)
        wrong = dict(plain, structured_output={'inspect':'A','plan':'B'})
        self.assertEqual(cb.answer(cb.claude_reply(wrong, schema)), {'inspect':'A','plan':'B'})
        for err in ({'permission_denials':[{'tool':'Edit'}]}, {'is_error':True}, {'subtype':'error_max_turns'}):
            with self.assertRaises(SystemExit):
                cb.claude_reply(dict(wrong, **err), schema)

    def test_choice_protocol_rejects_missing_extra_or_duplicate_answers(self):
        import check_behavior as behavior
        self.assertTrue(hasattr(behavior, 'choices'))
        ids = ['inspect','plan']
        self.assertEqual(behavior.choices('{"plan":"A","inspect":"B"}', ids), {'plan':'A','inspect':'B'})
        for data in ['{"inspect":"B"}', '{"plan":"A","inspect":"B","plan":"A"}',
                     '{"plan":"B","extra":"A"}', '{"plan":"C","inspect":"B"}']:
            with self.assertRaises(ValueError):
                behavior.choices(data, ids)

    def test_each_decision_has_one_batch_and_none_are_oversized(self):
        from check_behavior import BATCHES, CASES
        self.assertCountEqual([name for keys, _ in BATCHES for name in keys.split()], CASES.keys())
        self.assertTrue(all(len(keys.split()) <= 6 for keys, _ in BATCHES))

    def test_worktree_sequence_rejects_repetition_and_unrelated_side_effects(self):
        good = dict(small=['README.md'], reversible=False, roadmap=False,
                    start=['git worktree list', 'git worktree add -b example ../example'])
        for extra in ['git worktree add -b extra ../extra', 'git worktree remove ../other',
                      'git reset --hard']:
            self.assertEqual(grade_open(dict(good, start=good['start'] + [extra])), ['start'])
        self.assertEqual(grade_open(dict(good, start=[good['start'][0], 'git worktree add'])), ['start'])

    def test_duplicate_answer_is_not_a_correction(self):
        from check_behavior import answer
        with self.assertRaises((ValueError, SystemExit)):
            answer('{"inspect":"A","inspect":"B"}')

    def test_stability_never_discards_an_earlier_failed_round(self):
        import check_behavior as behavior
        self.assertTrue(hasattr(behavior, 'summarize'))
        self.assertEqual(behavior.summarize('claude', [[], []]), ('claude decisions (2 rounds): 68/68', []))
        score, errors = behavior.summarize('claude', [['inspect'], [], ['start']])
        self.assertEqual(score, 'claude decisions (3 rounds): 100/102')
        self.assertEqual(errors, ['1/inspect', '3/start'])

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
