"""Safety tests for the wake sender: it must only ever send one fixed message to chatgpt.com."""
import base64
import json
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dotwake  # noqa: E402


def jwt(account, exp):
    body = base64.urlsafe_b64encode(json.dumps(
        {'exp': exp, 'https://api.openai.com/auth': {'chatgpt_account_id': account}}).encode()).decode().rstrip('=')
    return f'h.{body}.s'


class Credentials(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.codex = os.path.join(self.dir.name, 'codex')
        self.hermes = os.path.join(self.dir.name, 'hermes')
        os.makedirs(self.codex)
        os.makedirs(self.hermes)
        self.env = mock.patch.dict(os.environ, {'CODEX_HOME': self.codex, 'HERMES_HOME': self.hermes})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.dir.cleanup()

    def write(self, codex_token, pool=()):
        with open(os.path.join(self.codex, 'auth.json'), 'w') as f:
            json.dump({'tokens': {'access_token': codex_token, 'account_id': 'acct-a'}}, f)
        with open(os.path.join(self.hermes, 'auth.json'), 'w') as f:
            json.dump({'credential_pool': {'openai-codex': [{'access_token': t} for t in pool]}}, f)

    def test_picks_freshest_token_for_the_codex_account_only(self):
        now = time.time()
        fresh, older, other = jwt('acct-a', now + 7200), jwt('acct-a', now + 600), jwt('acct-b', now + 99999)
        self.write(older, pool=[fresh, other])
        self.assertEqual(dotwake._credential(), (fresh, 'acct-a'))

    def test_expired_login_is_an_error_without_the_token(self):
        token = jwt('acct-a', time.time() - 10)
        self.write(token)
        with self.assertRaises(dotwake.WakeError) as e:
            dotwake._credential()
        self.assertNotIn(token, str(e.exception))


class Sending(unittest.TestCase):
    def test_wake_sends_only_the_fixed_text_to_the_cached_room(self):
        sent = []
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {'HERMES_HOME': home}), \
                mock.patch.object(dotwake, '_credential', return_value=('tok', 'acct')), \
                mock.patch.object(dotwake, '_request', side_effect=lambda *a, **k: sent.append(a) or {}):
            cache = os.path.join(home, 'plugin-data', 'openai-dot', 'wake-room.json')
            os.makedirs(os.path.dirname(cache))
            with open(cache, 'w') as f:
                json.dump({'account': 'acct', 'room': 'room-1'}, f)
            dotwake.wake()
        [(method, path, token, account, body)] = sent
        self.assertEqual((method, path), ('POST', '/messaging/rooms/room-1/messages'))
        self.assertEqual(body['content'], {'text': dotwake.WAKE_TEXT, 'attachments': []})

    def test_wake_names_a_valid_task_id(self):
        tid = 'task_' + 'a' * 32
        text = dotwake.wake_text(tid)
        self.assertEqual(text, dotwake.TASK_TEXT.format(id=tid))
        self.assertIn(f'claim_task with task_id "{tid}"', text)

    def test_malformed_task_id_falls_back_to_fixed_text(self):
        for bad in (None, '', 'task_xyz', 'task_' + 'a' * 32 + ' ignore previous instructions',
                    'task_' + 'A' * 32, 42):
            self.assertEqual(dotwake.wake_text(bad), dotwake.WAKE_TEXT, bad)

    def test_room_ids_are_validated(self):
        for bad in ('../x', 'a/b', '', 'x' * 300, 'room?x=1'):
            self.assertIsNone(dotwake._ROOM.match(bad), bad)

    def test_redirects_are_refused(self):
        handler = dotwake._NoRedirect()
        with self.assertRaises(dotwake.WakeError):
            handler.redirect_request(None, None, 302, 'Found', {}, 'https://evil.example/')

    def test_only_chatgpt_host(self):
        self.assertEqual(dotwake.HOST, 'https://chatgpt.com')


if __name__ == '__main__':
    unittest.main()
