"""Unit tests for the Hermes <-> dot2api translation. Standard library only:

    python3 -m unittest discover -s tests
"""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dotclient  # noqa: E402

LONG = 'Read a file.\n\n' + 'Usage notes. ' * 400


def tool(name, description=LONG):
    return {'type': 'function', 'function': {'name': name, 'description': description,
                                             'parameters': {'type': 'object', 'properties': {}}}}


class ToolDescriptions(unittest.TestCase):
    def test_compact_keeps_first_paragraph(self):
        [row] = dotclient.to_dot_tools([tool('read_file')])
        self.assertEqual(row['description'], 'Read a file.')
        self.assertEqual(row['name'], 'read_file')

    def test_full_and_none(self):
        self.assertEqual(dotclient.to_dot_tools([tool('t')], 'full')[0]['description'], LONG)
        self.assertNotIn('description', dotclient.to_dot_tools([tool('t')], 'none')[0])

    def test_compact_caps_a_single_long_paragraph(self):
        [row] = dotclient.to_dot_tools([tool('t', 'x' * 5000)])
        self.assertEqual(len(row['description']), 600)

    def test_client_rejects_unknown_mode(self):
        with mock.patch.dict(os.environ, {'DOT2API_TOOL_DESCRIPTIONS': 'tiny'}):
            with self.assertRaises(dotclient.DotError):
                dotclient.Client(api_key='k', base_url='http://127.0.0.1:1')


class Messages(unittest.TestCase):
    def test_roles_tool_calls_and_attachments(self):
        out = dotclient.to_dot_messages([
            {'role': 'developer', 'content': 'rules'},
            {'role': 'user', 'content': [{'type': 'text', 'text': 'hi'}, {'type': 'image_url'}]},
            {'role': 'assistant', 'content': None, 'tool_calls': [
                {'id': 'c1', 'function': {'name': 'read_file', 'arguments': '{"path": "a"}'}}]},
            {'role': 'tool', 'tool_call_id': 'c1', 'name': 'read_file', 'content': 'data'},
        ])
        self.assertEqual(out[0]['role'], 'system')
        self.assertIn('image_url omitted', out[1]['content'])
        self.assertEqual(out[2]['tool_calls'][0]['name'], 'read_file')
        self.assertEqual(out[3]['tool_call_id'], 'c1')


class Fit(unittest.TestCase):
    def test_small_payload_untouched(self):
        payload, note = dotclient.fit([{'role': 'user', 'content': 'hi'}], [])
        self.assertIsNone(note)
        self.assertEqual(payload['messages'][0]['content'], 'hi')

    def test_long_tool_output_capped_first(self):
        msgs = [{'role': 'user', 'content': 'go'},
                {'role': 'tool', 'tool_call_id': 'c', 'content': 'x' * 200_000},
                {'role': 'user', 'content': 'next'}]
        payload, note = dotclient.fit(msgs, [])
        self.assertIn('tool outputs capped', note)
        self.assertLessEqual(dotclient._size(payload), dotclient.INPUT_BUDGET)
        self.assertEqual(len(msgs[1]['content']), 200_000, 'fit must not mutate the caller')

    def test_old_turns_dropped_but_system_and_latest_kept(self):
        msgs = [{'role': 'system', 'content': 'rules'}]
        msgs += [{'role': 'user', 'content': 'y' * 20_000} for _ in range(10)]
        msgs.append({'role': 'user', 'content': 'latest'})
        payload, note = dotclient.fit(msgs, [])
        self.assertEqual(note, 'older turns dropped')
        self.assertEqual(payload['messages'][0]['content'], 'rules')
        self.assertEqual(payload['messages'][-1]['content'], 'latest')
        self.assertLessEqual(dotclient._size(payload), dotclient.INPUT_BUDGET)

    def test_never_starts_on_orphan_tool_result(self):
        msgs = [{'role': 'user', 'content': 'y' * 60_000},
                {'role': 'assistant', 'content': '', 'tool_calls': [{'id': 'c', 'name': 't', 'arguments': '{}'}]},
                {'role': 'tool', 'tool_call_id': 'c', 'content': 'z' * 400},
                {'role': 'user', 'content': 'y' * 60_000},
                {'role': 'user', 'content': 'latest'}]
        payload, _ = dotclient.fit(msgs, [])
        self.assertNotEqual(payload['messages'][0]['role'], 'tool')

    def test_impossible_request_raises_413(self):
        msgs = [{'role': 'user', 'content': 'q' * 300_000}]
        with self.assertRaises(dotclient.DotError) as e:
            dotclient.fit(msgs, [])
        self.assertEqual(e.exception.status_code, 413)


class ParseResult(unittest.TestCase):
    def test_final_answer(self):
        self.assertEqual(dotclient.parse_result({'content': 'done'}, {'read_file'}), ('done', []))

    def test_tool_calls_from_fenced_json_text(self):
        text = '```json\n{"tool_calls": [{"name": "read_file", "arguments": {"path": "a"}}]}\n```'
        content, calls = dotclient.parse_result(text, {'read_file'})
        self.assertIsNone(content)
        self.assertEqual(calls[0]['function']['name'], 'read_file')
        self.assertEqual(json.loads(calls[0]['function']['arguments']), {'path': 'a'})

    def test_unknown_tool_becomes_text(self):
        content, calls = dotclient.parse_result({'tool_calls': [{'name': 'rm_rf'}]}, {'read_file'})
        self.assertEqual(calls, [])
        self.assertIn("unknown tool 'rm_rf'", content)

    def test_plain_text(self):
        self.assertEqual(dotclient.parse_result('just words', set()), ('just words', []))


class WakerCooldown(unittest.TestCase):
    def test_one_wake_per_cooldown_across_callers(self):
        with tempfile.TemporaryDirectory() as home, \
                mock.patch.dict(os.environ, {'HERMES_HOME': home, 'DOT2API_WAKE_COOLDOWN_SECONDS': '60'}), \
                mock.patch.object(dotclient._dotwake, 'wake') as wake:
            a, b = dotclient.Waker(), dotclient.Waker()
            self.assertEqual(a.nudge(), 'sent')
            self.assertEqual(b.nudge(), 'recent')
            self.assertEqual(wake.call_count, 1)

    def test_nudge_passes_the_task_id_to_the_wake(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {'HERMES_HOME': home}), \
                mock.patch.object(dotclient._dotwake, 'wake') as wake:
            self.assertEqual(dotclient.Waker().nudge('task_' + 'b' * 32), 'sent')
            wake.assert_called_once_with('task_' + 'b' * 32)

    def test_failure_is_reported_not_raised(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {'HERMES_HOME': home}), \
                mock.patch.object(dotclient._dotwake, 'wake', side_effect=dotclient._dotwake.WakeError('no login')):
            self.assertEqual(dotclient.Waker().nudge(), 'failed: no login')


if __name__ == '__main__':
    unittest.main()
