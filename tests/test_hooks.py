import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Events(unittest.TestCase):
    def test_review_summary_requires_both_stages_matching_runner_mode_and_counts(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('gate', ROOT/'hooks/gate.py')
        gate = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gate)
        def status(cmd, output, **extra):
            event = dict(hook_event_name='PostToolUse', tool_response=dict(stdout=output, **extra))
            return gate.test_status(self.engine, event, gate.test_steps(cmd))
        cmd = 'python.exe -B tests/check_review.py claude'
        decisions = 'claude decisions 8/8\n'
        last = 'PASS claude reviewers 3/3 (excerpts)'
        full = decisions + 'skeptic UNVERIFIED unknown\nred-team BLOCK high\nsimplifier SUGGESTION low\n' + last
        files = full.replace('excerpts', 'files')
        for self.engine in ('claude','codex'):
            with self.subTest(client=self.engine):
                self.assertEqual(status(cmd, full), 'passed')
                self.assertEqual(status(cmd.replace('/', '\\')+' --files', files), 'passed')
                self.assertEqual(status(cmd, full, exit_code=1), 'failed')
                self.assertEqual(status(cmd, full, session_id=9), 'unknown')
                self.assertEqual(status(cmd, full, timed_out=True), 'failed')
                for output in ('', decisions, last, files, full.replace('claude','codex'), full+'\nmore',
                               full.replace('3/3','2/2'), full.replace('8/8','0/0'), full+'\n'+full,
                               full.replace('8/8','1/1'), 'PASS', 'claude decisions: 34/34'):
                    with self.subTest(output=output[-40:]):
                        self.assertEqual(status(cmd, output, exit_code=0), 'unknown')
                for output in (full.replace('8/8','7/8'), full.replace('3/3','1/3'),
                               'REVIEW FAILED: timeout\n'+full, 'Incorrect decisions [2]\n'+full):
                    self.assertEqual(status(cmd, output, exit_code=0), 'failed')
                self.assertEqual(status(cmd+' --bad', full, exit_code=0), 'unknown')
                self.assertEqual(status(cmd.replace('claude','--files claude'), files), 'passed')
                self.assertEqual(status(cmd.replace('tests/', ''), last, exit_code=0), 'unknown')
                self.assertEqual(status(cmd, 'REVIEW FAILED: error\n'+full), 'failed')
                probe = 'python -B tests/check_permissions.py codex'
                self.assertEqual(status(probe, 'codex permissions: 12/12'), 'passed')
                self.assertEqual(status(probe, 'codex permissions: 11/12', exit_code=0), 'failed')
                self.assertEqual(status(probe, 'codex permissions: 1/1', exit_code=0), 'unknown')
                self.assertEqual(status(probe, 'claude permissions: 12/12', exit_code=0), 'unknown')
                self.assertEqual(status(cmd.replace('claude','codex')+' --files', files, exit_code=0), 'unknown')
                self.assertEqual(status(cmd+' && '+cmd, full), 'unknown')
                self.assertEqual(status(cmd+' && '+cmd, full+'\n'+full), 'passed')
                self.assertEqual(status(cmd+' && '+cmd+' --files', full+'\n'+files), 'passed')
                self.assertEqual(status(cmd+' && '+cmd+' --files', full.replace('8/8','7/8')+'\n'+files), 'failed')
                self.assertEqual(status(cmd+' && python -m unittest', full.replace('3/3','1/3')+
                                        '\nRan 1 test in 0.001s\n\nOK'), 'failed')
                rounds = 'python -B tests/check_behavior.py claude --rounds 2'
                self.assertEqual(status(rounds, 'claude decisions (2 rounds): 68/68'), 'passed')
                self.assertEqual(status(rounds, 'claude decisions (2 rounds): 67/68'), 'failed')
                self.assertEqual(status(rounds, 'claude decisions (2 rounds): 34/34', exit_code=0), 'unknown')
                self.assertEqual(status(rounds, 'claude decisions: 34/34', exit_code=0), 'unknown')

    def test_review_failure_is_cleared_only_by_matching_complete_rerun(self):
        for self.engine in ('claude','codex'):
            with self.subTest(client=self.engine):
                cmd = 'python -B tests/check_review.py '+self.engine
                output = self.engine+' decisions 8/8\nPASS '+self.engine+' reviewers 3/3 (excerpts)'
                self.edit('api.py')
                self.check_run(cmd, {'stdout':output.replace('3/3','2/3')})
                self.check_run(cmd, {'exit_code':0})
                self.check_run(cmd, output, cwd='/other')
                self.assertIn('失敗', self.event('Stop').get('reason',''))
                self.check_run(cmd, {'stdout': output})
                self.assertEqual(self.event('Stop'), {})

    def test_late_result_kept_separate(self):
        self.event('PostToolUse', turn_id='new',tool_name='Edit',tool_input={'file_path':'x.kt'})
        self.event('PostToolUse', turn_id='old',tool_name='Bash',tool_input={'command':'pytest'},tool_response={'exit_code':0})
        self.assertEqual(self.event('Stop',turn_id='new').get('decision'),'block')

    def test_subagent_stop(self):
        self.event('PostToolUse', agent_id='one',tool_name='Edit',tool_input={'file_path':'x.kt'})
        self.assertEqual(self.event('SubagentStop',agent_id='one').get('decision'),'block')

    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.engine = 'codex'

    def event(self, name, **fields):
        script = ROOT / 'hooks' / 'gate.py'
        self.assertTrue(script.is_file(), 'no event adapter installed')
        data = dict(session_id=fields.pop('session_id','session'), hook_event_name=name, **fields)
        result = subprocess.run([sys.executable, '-B', str(script), self.engine],
                                env=dict(os.environ, AI_VERIFY_DIR=self.scratch.name),
                                input=json.dumps(data).encode(), capture_output=True, timeout=12)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(b'error', result.stderr.lower())
        return json.loads(result.stdout or b'{}')

    def patch(self, path='src/view.vue'):
        return self.event('PostToolUse', tool_name='apply_patch',
                          tool_input={'command': '*** Begin Patch\n*** Update File: '+path+'\n*** End Patch'})

    def edit(self, path):
        if self.engine == 'claude':
            return self.event('PostToolUse',tool_name='Edit',tool_input={'file_path':path})
        return self.patch(path)

    def check_run(self, command, result, cwd='/repo'):
        return self.event('PostToolUse',tool_name='Bash',cwd=cwd,
                          tool_input={'command':command},tool_response=result)

    def test_failed_suite_needs_its_own_successful_rerun_after_edit(self):
        for self.engine in ('claude','codex'):
            with self.subTest(engine=self.engine):
                self.edit('api.py')
                self.check_run('pytest backend',{'exit_code':1})
                self.edit('api.py')
                self.check_run('npm test',{'exit_code':0})
                self.check_run('pytest backend',{'exit_code':0},cwd='/other')
                self.assertIn('失敗',self.event('Stop').get('reason',''))
                self.check_run('pytest backend',{'exit_code':0})
                self.assertEqual(self.event('Stop'),{})

    def test_zero_exit_does_not_override_a_failure_or_empty_run(self):
        for self.engine in ('claude','codex'):
            for output in ('REJECTED (HTTP 400)', 'FAILED (failures=1)',
                           '=== 1 failed, 2 passed in 0.12s ===',
                           'Ran 0 tests in 0.000s\nOK', 'no tests ran in 0.03s',
                           'ACCEPTED - prompt_id: queued'):
                with self.subTest(engine=self.engine, output=output):
                    self.event('UserPromptSubmit',prompt='測試')
                    self.edit('service.py')
                    result=({'exit_code':0,'stderr':output} if self.engine=='claude'
                            else 'Process exited with code 0\nOutput:\n'+output)
                    self.check_run('python scripts/test_workflow.py sample.json',result)
                    self.assertEqual(self.event('Stop').get('decision'),'block')

    def test_claude_stdout_is_not_a_verdict(self):
        self.engine='claude'
        self.edit('app.py')
        self.check_run('pytest',{'stdout':'starting tests...','interrupted':False})
        self.assertIn('不明',self.event('Stop').get('reason',''))
        self.check_run('pytest',{'stdout':'3 passed in 0.3s'})
        self.assertEqual(self.event('Stop'),{})

    def test_native_disclosure_only_excuses_missing_native_checks(self):
        note='已執行其他檢查。編譯與測試未經 AI 驗證，請你執行確認。'
        for self.engine in ('claude','codex'):
            with self.subTest(engine=self.engine):
                self.edit('app/Main.kt')
                self.assertEqual(self.event('Stop',last_assistant_message=note),{})
                self.check_run('pytest',{'exit_code':1})
                self.assertIn('失敗',self.event('Stop',last_assistant_message=note)['reason'])
                self.event('UserPromptSubmit',prompt='檢查')
                self.edit('web.ts')
                self.edit('app/Main.kt')
                self.assertEqual(self.event('Stop',last_assistant_message=note)['decision'],'block')

    def test_technical_list_and_requested_languages_are_quiet(self):
        for self.engine in ('claude','codex'):
            for request,reply in [('只列套件名稱','frontend-compilation, git-worktree-workflow, task-level-check, test-code-cleanup'),
                                  ('請翻成葡萄牙文','Este texto faz parte de um teste para o sistema de respostas em outro idioma.'),
                                  ('不要用英文，請改用法文回答','Je vous remercie pour votre aide, voici mes commentaires sur les documents.')]:
                with self.subTest(engine=self.engine, request=request):
                    self.event('UserPromptSubmit',prompt=request)
                    self.assertEqual(self.event('Stop',last_assistant_message=reply),{})

    def test_language_warning_cannot_mask_a_missing_check(self):
        self.edit('app.py')
        result=self.event('Stop',last_assistant_message='English '*12)
        self.assertEqual(result['decision'],'block')
        self.assertIn('測試',result['reason'])

    def test_codex_edit_blocks_but_not_twice(self):
        self.patch()
        self.assertEqual(self.event('Stop')['decision'], 'block')
        self.assertFalse(self.event('Stop', stop_hook_active=True).get('decision'))

    def test_failed_check_does_not_count_as_pass(self):
        self.patch('src/rule.py')
        self.event('PostToolUse', tool_name='Bash', tool_input={'command': 'pytest'}, tool_response={'exit_code': 1})
        self.assertEqual(self.event('Stop')['decision'], 'block')

    def test_test_before_change_is_stale(self):
        self.event('PostToolUse', tool_name='Bash', tool_input={'command':'npm test'}, tool_response={'exit_code': 0})
        self.patch()
        self.assertEqual(self.event('Stop')['decision'], 'block')

    def test_parallel_sessions_independent(self):
        self.patch()
        self.assertFalse(self.event('Stop',session_id='second').get('decision'))
        self.assertEqual(self.event('Stop')['decision'], 'block')

    def test_test_after_edit(self):
        self.patch()
        self.event('PostToolUse', tool_name='Bash', tool_input={'command': 'npm run test'},
                   tool_response='Process exited with code 0\nOutput:\nok')
        self.assertFalse(self.event('Stop').get('decision'))

    def test_echo_is_not_evidence(self):
        self.patch()
        self.event('PostToolUse', tool_name='Bash',tool_input={'command':'echo pytest'},tool_response={'exit_code':0})
        self.assertEqual(self.event('Stop')['decision'], 'block')

    def test_new_prompt_resets(self):
        self.patch()
        self.event('UserPromptSubmit', prompt='現在只要分析')
        self.assertFalse(self.event('Stop').get('decision'))

    def test_claude_kotlin(self):
        self.engine = 'claude'
        self.event('PostToolUse', tool_name='Write',tool_input={'file_path':'src/test.kt'})
        self.assertEqual(self.event('Stop')['decision'],'block')

    def test_claude_failure(self):
        self.engine='claude'
        self.event('PostToolUse', tool_name='Edit', tool_input={'file_path':'Main.swift'})
        self.event('PostToolUseFailure', tool_name='Bash',tool_input={'command':'pytest'})
        self.assertEqual(self.event('Stop')['decision'],'block')

    def test_claude_gradle_result(self):
        self.engine='claude'
        self.event('PostToolUse', tool_name='Edit', tool_input={'file_path':'Main.kt'})
        self.event('PostToolUse', tool_name='Bash', tool_input={'command':'./gradlew testDebugUnitTest'},tool_response={'stdout':'OK','interrupted':False})
        self.assertFalse(self.event('Stop').get('decision'))

    def test_language_override(self):
        answer='This is an English response to an explicit request for an explanation in English.'
        warning=self.event('Stop',last_assistant_message=answer)
        self.assertIn('繁體中文',warning.get('systemMessage',''))
        self.assertNotIn('decision',warning)
        self.event('UserPromptSubmit', prompt='請用英文回答')
        self.assertEqual(self.event('Stop',last_assistant_message=answer),{})

    def test_no_secret_or_command_in_state(self):
        self.event('UserPromptSubmit',prompt='do not store me')
        self.patch()
        self.event('PostToolUse',tool_name='Bash',tool_input={'command':'echo do not store me'})
        for f in Path(self.scratch.name).iterdir():
            self.assertNotIn(b'do not store me', f.read_bytes())

    def test_no_false_check(self):
        for cmd in ['pytest || true','pytest --version','echo "docs; pytest passed"','pytest &']:
            with self.subTest(command=cmd):
                self.patch()
                self.event('PostToolUse',tool_name='Bash',tool_input={'command':cmd},tool_response={'exit_code':0})
                self.assertEqual(self.event('Stop').get('decision'),'block')

    def test_python_options(self):
        for cmd in ['python -B -m unittest discover',r'& .\.venv\Scripts\python.exe -m pytest']:
            with self.subTest(command=cmd):
                self.patch()
                self.event('PostToolUse',tool_name='Bash',tool_input={'command':cmd},tool_response={'exit_code':0})
                self.assertFalse(self.event('Stop').get('decision'))

    def test_unittest_summary_without_exit_code(self):
        # Codex may provide just the final chunk, even when the tool UI has an exit code.
        tail='.'*20+'\r\n'+'-'*70+'\r\nRan 51 tests in 27.361s\r\n\r\nOK\r\n'
        cmd='python.exe -B -m unittest discover -s tests'
        for self.engine, response in [('codex',tail), ('claude',{'stdout':'','stderr':tail,'interrupted':False})]:
            with self.subTest(engine=self.engine):
                self.edit('gate.py')
                self.check_run(cmd,response)
                self.assertEqual(self.event('Stop'),{})

    def test_unittest_summary_cannot_mask_missing_or_negative_evidence(self):
        cmd='python -m unittest'
        ok='Ran 1 test in 0.003s\n\nOK\n'
        for self.engine in ('codex','claude'):
            for response in ('OK\n','Ran 51 tests in 27.361s\n','Ran 0 tests in 0.000s\n\nOK\n',
                             ok+'more tests starting\n','FAILED (errors=1)\n'+ok,
                             {'exit_code':1,'stderr':ok}, {'interrupted':True,'stderr':ok},
                             {'session_id':33,'stdout':ok}):
                with self.subTest(engine=self.engine, response=response):
                    self.event('UserPromptSubmit',prompt='修正')
                    self.edit('gate.py')
                    self.check_run(cmd,response)
                    self.assertEqual(self.event('Stop').get('decision'),'block')

    def test_unittest_summary_only_resolves_the_same_failed_command(self):
        cmd='python -m unittest'
        summary='Ran 2 tests in 0.003s\n\nOK (skipped=1)\n'
        self.edit('gate.py')
        self.check_run(cmd,{'exit_code':1})
        self.check_run('pytest',summary)
        self.check_run(cmd,summary,cwd='/other')
        self.assertIn('失敗',self.event('Stop')['reason'])
        self.check_run(cmd,summary)
        self.assertEqual(self.event('Stop'),{})

    def test_codex_summary_needs_a_completed_unittest_command(self):
        ok='Ran 1 test in 0.003s\n\nOK\n'
        for command,output in [('python -m unittest','Process running with session ID 42\nOutput:\n'+ok),
                               ('pytest -m unittest',ok),('python -m unittest && pytest',ok)]:
            with self.subTest(command=command):
                self.edit('gate.py')
                self.check_run(command,output)
                self.assertIn('不明',self.event('Stop').get('reason',''))
        self.check_run('python -m unittest',ok)
        self.assertEqual(self.event('Stop'),{})

    def test_translation_target(self):
        self.event('UserPromptSubmit',prompt='請將繁體中文翻譯成英文')
        self.assertFalse(self.event('Stop',last_assistant_message='English '*12).get('decision'))

    def test_negated_language(self):
        self.event('UserPromptSubmit',prompt='不要用英文回答')
        warning=self.event('Stop', last_assistant_message='English '*12)
        self.assertIn('繁體中文',warning.get('systemMessage',''))
        self.assertNotIn('decision',warning)

    def test_deferred_test_is_not_a_result(self):
        self.engine='claude'
        self.event('PostToolUse',tool_name='Edit',tool_input={'file_path':'a.ts'})
        self.event('PostToolUse',tool_name='Bash',tool_input={'command':'npm test','run_in_background':True},tool_response={'stdout':''})
        self.assertEqual(self.event('Stop').get('decision'),'block')

    def test_failed_test_state_is_private_and_reset_by_next_prompt(self):
        for self.engine in ('claude','codex'):
            with self.subTest(engine=self.engine):
                self.edit('w.py')
                self.check_run('pytest private-case',{'exit_code':1,'output':'private-output'},cwd='/private-dir')
                for file in Path(self.scratch.name).glob('*.json'):
                    self.assertNotIn(b'private-',file.read_bytes())
                self.event('UserPromptSubmit',prompt='再試一次')
                self.edit('w.py')
                self.check_run('npm test',{'exit_code':0,'stdout':'0 failed, 7 passed'})
                self.assertEqual(self.event('Stop'),{})

    def test_failed_rerun_not_cleared_by_background_or_help(self):
        self.edit('job.py')
        self.check_run('pytest',{'exit_code':1})
        self.check_run('pytest',{'session_id':33})
        self.check_run('pytest --help',{'exit_code':0})
        self.assertIn('失敗',self.event('Stop').get('reason',''))
        self.check_run('pytest',{'exit_code':0})
        self.assertEqual(self.event('Stop'),{})

    def test_workstation_requires_a_complete_run_and_all_outputs(self):
        check = 'python -B scripts/test_workflow.py sample.json'
        run = check+' --run'
        for self.engine in ('claude', 'codex'):
            for command, out in [(check, 'PREFLIGHT ONLY: 2 nodes'),
                                 (run, 'SUBMITTED: pending'),
                                 (run, 'WORKFLOW VERIFIED: 0/0'),
                                 (run, 'WORKFLOW VERIFIED: 1/2'),
                                 (run, 'WORKFLOW FAILED: empty output'),
                                 (run, 'WORKFLOW VERIFIED: 1/1\nworking')]:
                with self.subTest(engine=self.engine, command=command, output=out):
                    self.event('UserPromptSubmit', prompt='驗收')
                    self.edit('app.py')
                    self.check_run(command, {'exit_code':0, 'stdout':out})
                    self.assertEqual(self.event('Stop').get('decision'), 'block')
            for command in (run, 'python scripts/run_and_monitor.py sample.json'):
                self.event('UserPromptSubmit', prompt='驗收')
                self.edit('app.py')
                self.check_run(command, 'WORKFLOW FAILED: output missing')
                self.check_run('pytest', {'exit_code':0})
                self.assertIn('失敗', self.event('Stop').get('reason',''))
                self.check_run(command, 'WORKFLOW VERIFIED: 2/2\r\n')
                self.assertEqual(self.event('Stop'), {})

    def test_workstation_literal_cd_keeps_directory_in_failure_key(self):
        cmd = r'cd "E:\VERIFY~1\AI Tools" && python -B scripts/test_workflow.py verify/sample.json --run'
        for self.engine in ('claude','codex'):
            self.edit('app.py')
            self.check_run(cmd, 'WORKFLOW FAILED: missing image')
            self.check_run(cmd.replace('AI Tools', 'other'), 'WORKFLOW VERIFIED: 1/1')
            self.assertIn('失敗', self.event('Stop').get('reason',''))
            self.check_run(cmd, 'WORKFLOW VERIFIED: 1/1')
            self.assertEqual(self.event('Stop'), {})
            for prefix in ('cd "$HOME" && ', 'cd project; ', 'cd dir || ', 'echo cd folder && '):
                self.edit('app.py')
                self.check_run(prefix+cmd.split(' && ')[1], 'WORKFLOW VERIFIED: 1/1')
                self.assertEqual(self.event('Stop').get('decision'), 'block')

    def test_workstation_preflight_retry_resolves_only_its_own_failure(self):
        check = 'python -B scripts/test_workflow.py sample.json'
        self.edit('app.py')
        self.check_run(check, 'WORKFLOW FAILED: node missing')
        self.check_run('pytest', {'exit_code':0})
        self.assertIn('失敗', self.event('Stop').get('reason',''))
        self.check_run(check, 'PREFLIGHT ONLY: 5 nodes, no job submitted')
        self.assertIn('不明', self.event('Stop').get('reason',''))
        self.check_run(check+' --run', 'WORKFLOW VERIFIED: 2/2')
        self.assertEqual(self.event('Stop'), {})

    def test_workstation_claude_directory_notice_is_not_test_output(self):
        self.engine = 'claude'
        cmd = r'cd "C:\TEMP~1\project" && python -B scripts/test_workflow.py x.json'
        reset = r'Shell cwd was reset to C:\TEMP~1\project'
        self.edit('app.py')
        self.check_run(cmd+' --run', {'stdout':'WORKFLOW VERIFIED: 2/2\r\n', 'stderr':reset})
        self.assertEqual(self.event('Stop'), {})
        for extra in ('waiting for output', 'WORKFLOW FAILED: corrupt'):
            self.edit('app.py')
            self.check_run(cmd+' --run', {'stdout':'WORKFLOW VERIFIED: 2/2', 'stderr':extra+'\n'+reset})
            self.assertEqual(self.event('Stop').get('decision'), 'block')

    def test_compound_guarded_powershell_keeps_the_completed_verdict(self):
        cmd = ('python.exe -B tests/check_behavior.py codex\n'
               'if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}\n'
               'python.exe -B tests/check_behavior.py codex --files')
        last = 'codex filesystem: 2/2\r\n'
        self.edit('app.py')
        self.check_run('python -B -m unittest discover -s tests', 'Ran 58 tests in 31.923s\n\nOK\n')
        self.assertEqual(self.event('Stop'), {})
        self.check_run(cmd, last)
        self.assertEqual(self.event('Stop'), {})
        # A guarded command is evidence in its own right, even without an earlier pass.
        self.edit('app.py')
        self.event('PostToolUse', tool_name='exec_command',
                   tool_input={'cmd':cmd.replace('\n','\r\n')},
                   tool_response={'output':'codex decisions: 26/26\r\n'+last})
        self.assertEqual(self.event('Stop'), {})

    def test_compound_honors_guarded_exit_codes_and_unittest_results(self):
        guard = '; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; '
        ok = 'Ran 1 test in 0.001s\n\nOK\n'
        for self.engine in ('claude','codex'):
            with self.subTest(engine=self.engine):
                self.edit('app.py')
                self.check_run('pytest backend'+guard+'npm test', {'exit_code':0})
                self.assertEqual(self.event('Stop'), {})
                self.edit('app.py')
                self.check_run('python -m unittest a && python -m unittest b',
                               {'stderr':ok+ok} if self.engine=='claude' else ok+ok)
                self.assertEqual(self.event('Stop'), {})

    def test_compound_partial_score_stays_failed_until_exact_retry(self):
        for self.engine in ('claude','codex'):
            cmd = 'python -B tests/check_behavior.py '+self.engine
            chain = cmd+' && '+cmd+' --files'
            last = self.engine+' filesystem: 2/2\n'
            full = self.engine+' decisions: 26/26\n'+last
            with self.subTest(engine=self.engine):
                self.edit('app.py')
                self.check_run(chain,{'exit_code':0,'stdout':full.replace('26/26','24/26')})
                self.check_run('npm test',{'exit_code':0})
                self.check_run(chain, full, cwd='/other')
                self.assertIn('失敗',self.event('Stop').get('reason',''))
                self.check_run(chain, {'stdout':full} if self.engine=='claude' else full)
                self.assertEqual(self.event('Stop'), {})
                self.edit('app.py')
                self.check_run(cmd, self.engine+' decisions: 24/26\nUnexpected choices: design, start\n')
                self.assertIn('失敗',self.event('Stop').get('reason',''))
                self.check_run(cmd, self.engine+' decisions: 26/26\n')
                self.assertEqual(self.event('Stop'), {})

    def test_compound_incomplete_or_wrong_summary_cannot_pass(self):
        a = 'python -B tests/check_behavior.py codex'
        b = a+' --files'
        unit = 'python -m unittest'
        ok = 'Ran 1 test in 0.001s\n\nOK\n'
        for self.engine in ('claude','codex'):
            for cmd, output in [(a+' && '+b,'codex decisions: 26/26'),
                                (a+' && '+b,'claude filesystem: 2/2'),
                                (a+' && '+b,'codex filesystem: 0/0'),
                                (a+' && '+b,'codex filesystem: 2/2\nstill running'),
                                (unit+' a && '+unit+' b',ok),
                                (unit+' && npm test',ok),
                                ('pytest && npm test','1 passed in 0.3s')]:
                with self.subTest(engine=self.engine, cmd=cmd, output=output):
                    self.event('UserPromptSubmit',prompt='檢查')
                    self.edit('app.py')
                    self.check_run(cmd,{'stdout':output})
                    self.assertEqual(self.event('Stop').get('decision'),'block')

    def test_compound_masking_and_unguarded_sequences_are_not_evidence(self):
        for separator in ('\n','; ',' || ', ' | ', ' && echo ok && ',
                          '\nif ($LASTEXITCODE -ne 0) {exit 0}\n',
                          '\nif ($LASTEXITCODE -eq 0) {exit $LASTEXITCODE}\n',
                          ' # && ', ' && pytest --help && '):
            with self.subTest(separator=separator):
                self.edit('app.py')
                self.check_run('pytest'+separator+'npm test',{'exit_code':0})
                self.assertEqual(self.event('Stop').get('decision'),'block')

    def test_compound_behavior_scores_are_scoped_to_the_runner(self):
        self.edit('app.py')
        self.check_run('pytest && npm test', {'exit_code':0,'stdout':'codex decisions: 24/26\n2 passed'})
        self.assertEqual(self.event('Stop'), {})
        runner = 'python -B tests/check_behavior.py codex'
        cmd = runner+' && '+runner+' --files'
        self.check_run(cmd, 'Unexpected choices: start, design\n')
        self.check_run('pytest',{'exit_code':0})
        self.assertIn('失敗', self.event('Stop').get('reason',''))
        self.check_run(cmd, 'codex filesystem: 2/2\n')
        self.assertEqual(self.event('Stop'), {})

    def test_compound_failures_survive_an_unrelated_success(self):
        for self.engine in ('claude','codex'):
            with self.subTest(engine=self.engine):
                self.edit('app.py')
                self.check_run('pytest && npm test',{'exit_code':1})
                self.check_run('npm test',{'exit_code':0})
                self.assertIn('失敗',self.event('Stop').get('reason',''))
                self.check_run('pytest && npm test',{'exit_code':0})
                self.assertEqual(self.event('Stop'),{})

    def test_claude_failure_event_is_resolved_only_by_the_same_check(self):
        self.engine='claude'
        self.edit('a.py')
        self.event('PostToolUseFailure',tool_name='Bash',cwd='/repo',tool_input={'command':'pytest'})
        self.check_run('npm test',{'stdout':'PASS web.test.js'})
        self.assertEqual(self.event('Stop').get('decision'),'block')
        self.check_run('pytest',{'stdout':'1 passed in 0.1s'})
        self.assertEqual(self.event('Stop'),{})

    def test_empty_or_queued_result_does_not_clear_a_failure(self):
        self.edit('api.py')
        self.check_run('pytest',{'exit_code':1})
        self.check_run('pytest',{'exit_code':0,'stdout':'collected 0 items'})
        self.assertIn('失敗',self.event('Stop').get('reason',''))

    def test_technical_error_fixture_is_not_a_failure_summary(self):
        self.edit('api.py')
        self.check_run('pytest',{'exit_code':0,'stdout':'fake service returned 1 error response\n3 passed in 0.2s'})
        self.assertEqual(self.event('Stop'),{})

    def test_chinese_answer_request_does_not_suppress_language_warning(self):
        self.event('UserPromptSubmit',prompt='用中文回答')
        result=self.event('Stop',last_assistant_message='English '*12)
        self.assertIn('繁體中文',result.get('systemMessage',''))
        self.assertNotIn('decision',result)
