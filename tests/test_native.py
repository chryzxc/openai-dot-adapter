import unittest
from unittest.mock import patch
import dotnative as n


class NativeTests(unittest.TestCase):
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
