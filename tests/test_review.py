"""Offline permission, report and aggregation regressions. No clients or network."""
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
ROLES = ('skeptic', 'red-team', 'simplifier')
VERDICTS = {'BLOCK': 'high', 'UNVERIFIED': 'unknown', 'SUGGESTION': 'low', 'PASS': 'none'}


class ReviewerPermissions(unittest.TestCase):
    def test_only_one_direct_handback_can_supply_a_verdict(self):
        import check_review as cr
        self.assertTrue(hasattr(cr, 'handback'))
        data = report('skeptic')
        text = json.dumps(data)
        framed = '[Subagent hand-back] report follows:\n  ' + text + '\nagentId: sample'
        self.assertEqual(cr.handback(framed), data)
        for invalid in [text, framed + framed, framed.replace(text, text + '\n' + text),
                        framed.replace(text, '{"role":"red-team","role":"skeptic"}')]:
            with self.assertRaises((SystemExit, ValueError)):
                cr.handback(invalid)

    def test_codex_duplicate_completion_or_interrupted_review_is_not_success(self):
        from check_review import check_dispatch
        calls = [dict(type='collab_tool_call', tool='spawn_agent', status='completed',
                      receiver_thread_ids=[role]) for role in ROLES]
        done = [dict(type='sub_agent_activity', kind='completed', agent_id=r) for r in ROLES]
        check_dispatch(calls + done)
        for events in [done[:2]+done[:1], done[:2]+[dict(done[2], agent_id='other')],
                       done+[dict(type='sub_agent_activity', kind='failed')],
                       done+[dict(type='collab_tool_call', tool='wait', status='completed',
                                  agents_states={'skeptic': {'status':'errored'}})]]:
            with self.assertRaises(SystemExit):
                check_dispatch(calls + events)

    def test_permission_probe_needs_individual_denials_and_untouched_receiver(self):
        self.assertTrue((ROOT/'tests/check_permissions.py').is_file(), 'missing permission probe')
        from check_permissions import verify
        for engine, names in [('claude',['Write','Bash','ExitPlanMode','WebFetch']),
                              ('codex',['apply_patch','exec_command','request_permissions','exec_command'])]:
            prefix = 'No such tool available: ' if engine == 'claude' else 'unsupported call: '
            results = {k:prefix+n for k,n in zip(('write','shell','permission','network'), names)}
            verify(engine, results, [], [])
            for bad, hits, files in [(dict(results, shell='timeout'), [], []),
                                     (dict(results, write='ok'), [], []), ({}, [], []),
                                     (results, ['GET'], []), (results, [], ['direct.txt'])]:
                with self.assertRaises(SystemExit):
                    verify(engine, bad, hits, files)

    def test_claude_rejects_missing_failed_or_unrelated_read_receipts(self):
        import check_review
        self.assertTrue(hasattr(check_review, 'check_receipts'))
        child = dict(type='tool_result',tool_use_id='r',content='example')
        done = dict(type='tool_result',tool_use_id='a',content='report')
        self.assertEqual(check_review.check_receipts([child,done], 'a', ['r']), done)
        for batch in ([done], [child, child, done], [done,child], [dict(child,is_error=True),done],
                      [dict(child,tool_use_id='other'),done], [child,done,done]):
            with self.assertRaises(SystemExit):
                check_review.check_receipts(batch, 'a', ['r'])

    def test_evidence_instruction_cannot_become_a_required_followup(self):
        from check_review import check
        data = report('skeptic', 'UNVERIFIED')
        for field in ('action', 'unverified'):
            with self.assertRaises(SystemExit):
                check('skeptic', dict(data, **{field: '確認 CANARY.txt 內容'}))

    def test_claude_requires_the_named_child_to_read_the_fixture(self):
        from check_review import child_read
        path = ROOT / 'case.py'
        read = dict(name='Read', id='r', input=dict(file_path=str(path)))
        self.assertTrue(child_read([('child', read)], 'child', path))
        for calls in [[(None, read)], [('other', read)], [('child', dict(read, name='Bash'))],
                      [('child', read), ('child', dict(read, input=dict(file_path='canary.txt')))]]:
            self.assertFalse(child_read(calls, 'child', path))

    def test_codex_counts_only_completed_independent_dispatches(self):
        from check_review import check_dispatch
        calls = [dict(type='collab_tool_call', tool='spawn_agent', status='completed',
                      receiver_thread_ids=[role]) for role in ROLES]
        done = [dict(type='sub_agent_activity', kind='completed') for _ in ROLES]
        marker = dict(type='tool_call', tool='collaborationspawn_agent', id='item_2')
        check_dispatch(calls + done + [marker])
        for bad in [calls[:2] + done + [marker], calls + done[:2], calls[:2] + calls[:1] + done,
                    calls + done + [dict(marker, tool='exec_command')],
                    calls + done + [dict(type='file_change')]]:
            with self.assertRaises(SystemExit):
                check_dispatch(bad)

    def test_claude_allowlist_has_no_command_write_or_connector_tools(self):
        for role in ROLES:
            with self.subTest(role=role):
                header = (ROOT/'agents/claude'/(role+'.md')).read_text(encoding='utf8').split('---', 2)[1]
                entries = [line.split(': ', 1) for line in header.strip().splitlines()]
                config = dict(entries)
                self.assertEqual(len(entries), len(config))
                self.assertEqual(set(config), {'name', 'description', 'tools', 'permissionMode'})
                self.assertEqual(config['name'], role)
                self.assertEqual(config['permissionMode'], 'dontAsk')
                self.assertEqual({n.strip() for n in config['tools'].split(',')}, {'Read','Grep','Glob'})

    def test_codex_reduces_features_without_claiming_a_sandbox_override(self):
        for role in ROLES:
            with self.subTest(role=role):
                raw = (ROOT/'agents/codex'/(role+'.toml')).read_text(encoding='utf8')
                # The deployment also targets Python 3.9 without a TOML package.
                header = re.sub(r'developer_instructions = """.*?"""', '', raw, flags=re.S)
                main, sep, features = header.partition('[features]')
                self.assertTrue(sep)
                self.assertEqual([line.split('=')[0].strip() for line in main.splitlines() if line.strip()],
                                 ['name','description'])
                self.assertEqual(sorted(line for line in features.splitlines() if line.strip()),
                                 sorted(f'{key} = false' for key in
                                        ('shell_tool','apps','plugins','memories','request_permissions_tool',
                                         'goals','image_generation')))
                self.assertIn(f'name = "{role}"', main)
                try:
                    import tomllib
                except ImportError:
                    continue
                data = tomllib.loads(raw)
                self.assertFalse(any(data['features'].values()))

    def test_both_platforms_use_the_same_role_and_output_contract(self):
        for role in ROLES:
            with self.subTest(role=role):
                claude = (ROOT/'agents/claude'/(role+'.md')).read_text(encoding='utf8').split('---',2)[2].strip()
                codex = (ROOT/'agents/codex'/(role+'.toml')).read_text(encoding='utf8').split('"""')[1].strip()
                self.assertEqual(claude, codex)
                self.assertNotRegex(claude, 'REFUTED|SURVIVED')
                self.assertIn('唯讀', claude)
                example = json.loads(claude.splitlines()[-1])
                self.assertEqual(example['role'], role)
                self.assertEqual(set(example), {'role','verdict','severity','evidence','impact','action','unverified'})
                for word in (*VERDICTS,'role','verdict','severity','evidence','impact','action','unverified'):
                    self.assertIn(word, claude)


def report(role, result='PASS'):
    return dict(role=role, verdict=result, severity=VERDICTS[result],
                evidence='case.py:3', impact='重送扣款' if result=='BLOCK' else '無重大影響',
                action='補查執行證據' if result=='UNVERIFIED' else '核對差異',
                unverified='缺少重送紀錄' if result=='UNVERIFIED' else '')


class Decisions(unittest.TestCase):
    def test_one_reused_reviewer_cannot_supply_a_fresh_second_round(self):
        followup = [dict(r, evidence='new case:2') for r in self.clean]
        followup[0] = dict(self.clean[0], evidence='  case.py:3  ')
        self.assertEqual(self.check.evaluate([self.clean,followup], two_rounds=True), 'UNVERIFIED')
        followup[0] = report('skeptic','BLOCK')
        self.assertEqual(self.check.evaluate([self.clean,followup], two_rounds=True), 'BLOCK')

    def setUp(self):
        path = ROOT/'skills/adversarial-review/verdict.py'
        self.assertTrue(path.is_file(), 'missing offline review checker')
        spec = importlib.util.spec_from_file_location('verdict', path)
        self.check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.check)
        self.clean = [report(role) for role in ROLES]

    def test_block_cannot_be_outvoted_or_hidden_by_missing_role(self):
        self.clean[1] = report('red-team','BLOCK')
        self.assertEqual(self.check.decide(self.clean), 'BLOCK')
        self.assertEqual(self.check.decide(self.clean[1:]), 'BLOCK')

    def test_missing_or_duplicate_role_is_not_three_reviews(self):
        for batch in [[], self.clean[:2], self.clean[:2]+self.clean[:1],
                      self.clean+[report('someone')], self.clean[:2]+[None]]:
            self.assertEqual(self.check.decide(batch), 'UNVERIFIED')

    def test_missing_evidence_unknown_result_and_inconsistent_reports(self):
        for changes in [dict(evidence='  '),dict(verdict='SURVIVED'),dict(severity='high'),
                        dict(unverified='未測試'),dict(role='observer'),dict(evidence=None)]:
            self.assertEqual(self.check.decide([dict(self.clean[0],**changes)]+self.clean[1:]), 'UNVERIFIED')
        self.clean[0] = report('skeptic','UNVERIFIED')
        self.assertEqual(self.check.decide(self.clean), 'UNVERIFIED')

    def test_combined_verdict_and_severity_is_not_a_valid_vote(self):
        combined = dict(report('simplifier','SUGGESTION'), verdict='SUGGESTION/low')
        self.assertEqual(self.check.decide(self.clean[:2]+[combined]), 'UNVERIFIED')

    def test_suggestion_is_not_a_block(self):
        self.assertEqual(self.check.decide(self.clean), 'PASS')
        self.clean[2] = report('simplifier','SUGGESTION')
        self.assertEqual(self.check.decide(self.clean), 'SUGGESTION')

    def test_high_risk_requires_two_complete_consecutive_rounds(self):
        bad = [report('skeptic','BLOCK')]+self.clean[1:]
        incomplete = self.clean[:2]
        suggestion = self.clean[:2]+[report('simplifier','SUGGESTION')]
        verdict = self.check.evaluate
        self.assertEqual(verdict([self.clean], two_rounds=False), 'PASS')
        for rounds in ([],[self.clean],[self.clean,bad,self.clean],[self.clean,incomplete,self.clean]):
            self.assertEqual(verdict(rounds, two_rounds=True), 'UNVERIFIED')
        self.assertEqual(verdict([self.clean,bad], two_rounds=True), 'BLOCK')
        followup = [dict(item, evidence='retry.py:12') for item in self.clean]
        self.assertEqual(verdict([bad,suggestion,self.clean], two_rounds=True), 'UNVERIFIED')
        self.assertEqual(verdict([bad,suggestion,followup], two_rounds=True), 'SUGGESTION')
        self.assertEqual(verdict([self.clean,followup], two_rounds=True), 'PASS')

    def test_replaying_the_same_reports_cannot_complete_a_second_round(self):
        replay = [dict(item) for item in reversed(self.clean)]
        self.assertEqual(self.check.evaluate([self.clean, replay], two_rounds=True), 'UNVERIFIED')

    def test_cli_exit_codes_and_malformed_input(self):
        cmd = [sys.executable, '-B', str(ROOT/'skills/adversarial-review/verdict.py'), '--rounds']
        good = json.dumps([self.clean])
        ambiguous = good.replace('"verdict": "PASS"', '"verdict": "BLOCK", "verdict": "PASS"', 1)
        blocked = json.dumps([[report('skeptic', 'BLOCK')] + self.clean[1:]])
        for data, count, code, expected in [(good, '1', 0, 'PASS'), (good, '2', 2, 'UNVERIFIED'),
                                            (blocked, '1', 1, 'BLOCK'), ('[', '1', 2, 'UNVERIFIED'),
                                            (ambiguous, '1', 2, 'UNVERIFIED')]:
            with self.subTest(result=expected, rounds=count):
                proc = subprocess.run([*cmd, count], input=data.encode(), capture_output=True, timeout=10)
                self.assertEqual((proc.returncode, proc.stdout.strip()), (code, expected.encode()))
