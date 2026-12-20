from http.client import HTTPConnection
import json
import secrets
import threading
import unittest
from unittest.mock import patch
import adapter


class EndpointTests(unittest.TestCase):
    @patch('dotnative.ask', return_value='test reply')
    def test_api(self, ask):
        with self.assertRaises(ValueError):
            adapter.server('', 0)
        key = secrets.token_hex(32)
        with adapter.server(key, 0) as http:
            self.assertEqual(http.server_address[0], '127.0.0.1')
            def request(method, path, data=None, token=key):
                thread = threading.Thread(target=http.handle_request, daemon=True)
                thread.start()
                conn = HTTPConnection(*http.server_address, timeout=5)
                conn.request(method, '/v1/'+path, json.dumps(data), {'Authorization':'Bearer '+token})
                res = conn.getresponse()
                body = res.read()
                conn.close()
                thread.join(2)
                return res.status, body
            self.assertEqual(request('GET','models',token='bad')[0],401)
            self.assertIn(b'dot-native',request('GET','models')[1])
            payload = dict(model='dot-native', messages=[dict(role='user', content='hey')])
            for streaming in (True,False):
                status, body = request('POST','chat/completions', dict(payload,stream=streaming))
                self.assertEqual(status,200)
                self.assertIn(b'test reply',body)
                self.assertEqual(b'[DONE]' in body,streaming)
