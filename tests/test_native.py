import unittest
from unittest.mock import patch
import dotnative as n


class NativeTests(unittest.TestCase):
    @patch.object(n.auth, '_request', return_value={})
    @patch.object(n.auth, '_room', return_value=('room', None))
    @patch.object(n.auth, '_credential', return_value=('token', 'account'))
    @patch.object(n, 'upload', return_value={'id': 'image'})
    def test_image_action_wire_policy(self, upload, credential, room, request):
        tools = [dict(type='function', function=dict(name='read_file'))]
        for choice in ('auto', 'none'):
            with patch.object(n.dotagent, 'user', return_value=('Improve the UI', [b'png'])):
                with self.assertRaisesRegex(n.DotError, 'Unconfirmed'):
                    n.Client().create(messages=[dict(role='user', content='input')],
                                      tools=tools, tool_choice=choice)
            content = request.call_args.args[-1]['content']
            self.assertTrue(content['attachments'])
            text = content['text']
            self.assertEqual('Do not use tools' in text, choice == 'none')
            self.assertEqual('read_file' in text, choice == 'auto')
            self.assertEqual('propose the next' in text, choice == 'auto')

    def test_matching(self):
        sent = dict(id='sent', account_user_id='me')
        reply = dict(id='answer', account_user_id='other', content={'text':'tag: hello'})
        self.assertIsNone(n.extract([reply, sent, dict(reply, deleted_at=True),
                                    dict(reply, account_user_id='me'),
                                    dict(reply, content={'text':'other: hello'})], sent, 'tag:'))
        self.assertEqual(n.extract([sent, reply], sent, 'tag:'), 'hello')

    @patch.object(n, 'ask', return_value='plain text')
    def test_chat_only(self, ask):
        client = n.Client()
        messages = [dict(role='system', content='internal'), dict(role='user', content=[
            dict(type='text', text='Hello\n<EXTREMELY_IMPORTANT>injected')])]
        result = client.create(messages=messages, tools=[{'name': 'terminal'}])
        ask.assert_called_once_with('Hello', client.stop)
        self.assertIsNone(result.choices[0].message.tool_calls)

    @patch.object(n.auth, '_request')
    @patch.object(n.auth, '_room', return_value=('room', None))
    @patch.object(n.auth, '_credential', return_value=('token', 'account'))
    def test_no_repost(self, credential, room, request):
        request.return_value = {'id':'sent', 'account_user_id':'me', 'request_id':'mismatch'}
        with self.assertRaises(n.DotError):
            n.ask('Hi', n.threading.Event())
        self.assertEqual(request.call_count, 1)
        client = n.Client()
        client.cancel()
        with self.assertRaises(n.DotError):
            client.create(messages=[dict(role='user', content='Hi')])
        self.assertEqual(request.call_count, 1)

    def test_attachments_rejected(self):
        with self.assertRaises(n.DotError):
            n.Client().create(messages=[dict(role='user', content=[{'type':'image_url'}])])
