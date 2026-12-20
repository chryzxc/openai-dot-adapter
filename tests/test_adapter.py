import unittest
from unittest.mock import patch
import dotnative as n

TOOLS = [dict(type='function', function=dict(name='lookup', parameters=dict(
    properties={'id': {'type':'string'}}, required=['id'])))]
USER = dict(role='user', content='Look up A')
CALL = '{"name":"lookup","arguments":{"id":"A"}}'


class AdapterTests(unittest.TestCase):
    @patch('dotagent.review')
    @patch('dotnative.ask', side_effect=[CALL, '{"answer":"done"}'])
    def test_roundtrip(self, ask, review):
        client = n.Client()
        msg = client.create(messages=[USER], tools=TOOLS).choices[0].message
        call = msg.tool_calls[0]
        self.assertEqual(call.function.name, 'lookup')
        result = dict(role='tool', tool_call_id=call.id, content='found')
        reply = client.create(messages=[USER, msg.model_dump(), result], tools=TOOLS)
        self.assertIn('found', ask.call_args.args[0])
        self.assertEqual(reply.choices[0].message.content, 'done')
        self.assertEqual(review.call_count, 2)

    @patch('dotnative.ask', return_value=CALL)
    def test_rejections(self, ask):
        with patch('dotagent.review', side_effect=n.DotError('Denied',400)):
            with self.assertRaises(n.DotError):
                n.Client().create(messages=[USER], tools=TOOLS)
        for answer in ['{}', CALL.replace('lookup','terminal'), CALL.replace('id','bogus')]:
            ask.return_value = answer
            with self.assertRaises(n.DotError):
                n.Client().create(messages=[USER], tools=TOOLS)
        with self.assertRaises(n.DotError):
            n.Client().create(messages=[USER, dict(role='tool', content='bad')], tools=TOOLS)

    @patch('dotnative.ask', return_value='hello')
    def test_bad_image(self, ask):
        with self.assertRaises(n.DotError):
            n.Client().create(messages=[dict(role='user',content='Hi\n[Image attached at: /etc/passwd]')])
        ask.assert_not_called()
