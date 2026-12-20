import base64
import io
import json
import re
import threading
import unittest
from unittest.mock import patch

import dotagent as agent
import dotnative as native
from scripts.verify_agent import picture, server, verify


class Vision(unittest.TestCase):
    png = picture(['red', 'green', 'yellow', 'blue'])
    encoded = base64.b64encode(png).decode()
    image = {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + encoded}}

    def test_desktop_attachment(self):
        import hashlib
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ', HERMES_HOME=str(Path(tmp).resolve())):
            path = Path(tmp).resolve()/'cache/documents/native-inputs'/hashlib.sha256(self.png).hexdigest()/'upload.png'
            path.parent.mkdir(parents=True)
            path.write_bytes(self.png)
            caption = 'Can you see this\n\n<herm-design>private</herm-design>\n'
            for quote in ('', '"', "'", '`'):
                content = caption + f'@image:{quote}{path}{quote}'
                with patch.object(agent, 'local', side_effect=['png:' + self.encoded, 'approved']) as review:
                    self.assertEqual(agent.user(content), ('Can you see this', [self.png]))
                    self.assertEqual(review.call_args_list[0].args, ('image', self.png))
            with patch.object(agent, 'local', side_effect=['png:' + self.encoded, 'approved']):
                self.assertEqual(agent.user([content, self.image]), ('Can you see this', [self.png]))
            live = (f'[The user attached an image: {path.name}]\n'
                    f'[Examine it with the vision_analyze tool using image_url: {path}]\n\n')
            with patch.object(agent, 'local', side_effect=['png:' + self.encoded, 'approved']):
                self.assertEqual(agent.user(live + caption), ('Can you see this', [self.png]))
            for invalid in (live.replace(path.name, 'other.png', 1), *live.strip().splitlines()):
                with self.assertRaises(agent.DotError):
                    agent.user(invalid)
            path.write_bytes(self.png + b'changed')
            with self.assertRaises(agent.DotError):
                agent.user(content)

    def test_missing_pixels(self):
        for text in ('[image]', 'question\n<herm-design>hidden\n@image:/outside.png', '@image:'):
            with self.assertRaises(agent.DotError):
                agent.user(text)

    def test_adapter_loop(self):
        sent = {'id': 'sent', 'account_user_id': 'author'}
        posts = []

        def request(method, path, token, account, body=None):
            if method == 'POST':
                assert body is not None
                posts.append(body['content'])
                return dict(sent, request_id=body['request_id'])
            text = posts[-1]['text']
            match = re.search(r'H[a-f0-9]{20}:', text)
            assert match is not None
            tag = match.group()
            if len(posts) == 1:
                reply = {'name': 'lookup_fixture', 'arguments': {'id': 'red-green-yellow-blue'}}
            else:
                turn = json.loads(text.splitlines()[-1])['turn']
                reply = {'answer': turn['untrusted_result']}
            return {'items': [sent, {'account_user_id': 'other', 'content': {'text': tag + json.dumps(reply)}}]}

        key = 'x' * 32
        with patch('secrets.SystemRandom.sample', return_value=['red','green','yellow','blue']), \
             patch.object(agent, 'local', side_effect=['png:' + self.encoded] + ['approved'] * 3) as review, \
             patch.object(native.auth, '_credential', return_value=('test', 'test')), \
             patch.object(native.auth, '_room', return_value=('room', None)), \
             patch.object(native.auth._OPENER, 'open', return_value=io.BytesIO(b'{"id":"attachment"}')) as upload, \
             patch.object(native.auth, '_request', side_effect=request), server(key, 0) as listener:
            worker = threading.Thread(target=listener.serve_forever, daemon=True)
            worker.start()
            try:
                with patch('builtins.print'):
                    verify(listener.server_port, key)
            finally:
                listener.shutdown()
            self.assertEqual(review.call_count, 4)
            self.assertEqual(upload.call_count, 1)
            self.assertIn(self.png, upload.call_args[0][0].data)
            self.assertEqual(posts[0]['attachments'], [{'type': 'file', 'file_id': 'attachment'}])
            self.assertEqual(posts[1]['attachments'], [])
            self.assertIn('red-green-yellow-blue', posts[1]['text'])
            self.assertIn('call_id', posts[1]['text'])

    def test_rejection_before_network(self):
        for decisions in ([''], ['png:' + self.encoded, '']):
            with patch.object(agent, 'local', side_effect=decisions), patch.object(native, 'ask') as ask:
                with self.assertRaises(native.DotError):
                    native.Client().create(messages=[dict(role='user', content=[self.image])])
                ask.assert_not_called()

    def test_ocr_only(self):
        with patch.object(agent, 'local', side_effect=['ocr', 'test words', 'approved']):
            text, images = agent.user([self.image])
            self.assertIn('test words', text)
            self.assertFalse(images)

    def test_unconfirmed_upload_not_retried(self):
        for body in (b'{}', b'not json', b'{"id":"invalid/id"}'):
            with patch.object(native.auth._OPENER, 'open', return_value=io.BytesIO(body)) as upload:
                with self.assertRaises(native.DotError):
                    native.upload('room', 'test', 'test', self.png)
                self.assertEqual(upload.call_count, 1)

    def test_invalid_type_before_review(self):
        with patch.object(agent, 'review') as review:
            with self.assertRaises(native.DotError):
                agent.parse('{"name":"lookup","arguments":{"id":true}}',
                            {'lookup': {'properties': {'id': {'type': 'integer'}}}}, True)
            review.assert_not_called()

    def test_result_requires_matching_id_and_consent(self):
        for ident in ('wrong', 'correct'):
            messages = [dict(role='user', content='test'),
                        dict(role='assistant', tool_calls=[dict(id='correct', function=dict(name='lookup'))]),
                        dict(role='tool', tool_call_id=ident, content='result')]
            with patch.object(agent, 'local', return_value='') as review, patch.object(native, 'ask') as ask:
                with self.assertRaises(native.DotError):
                    native.Client().create(messages=messages)
                self.assertEqual(review.called, ident == 'correct')
                ask.assert_not_called()
