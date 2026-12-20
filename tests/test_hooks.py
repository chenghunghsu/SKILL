import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Events(unittest.TestCase):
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
        self.assertEqual(self.event('Stop',last_assistant_message=answer)['decision'],'block')
        self.event('UserPromptSubmit', prompt='請用英文回答')
        self.assertFalse(self.event('Stop',last_assistant_message=answer).get('decision'))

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

    def test_translation_target(self):
        self.event('UserPromptSubmit',prompt='請將繁體中文翻譯成英文')
        self.assertFalse(self.event('Stop',last_assistant_message='English '*12).get('decision'))

    def test_negated_language(self):
        self.event('UserPromptSubmit',prompt='不要用英文回答')
        self.assertEqual(self.event('Stop', last_assistant_message='English '*12).get('decision'),'block')

    def test_deferred_test_is_not_a_result(self):
        self.engine='claude'
        self.event('PostToolUse',tool_name='Edit',tool_input={'file_path':'a.ts'})
        self.event('PostToolUse',tool_name='Bash',tool_input={'command':'npm test','run_in_background':True},tool_response={'stdout':''})
        self.assertEqual(self.event('Stop').get('decision'),'block')
