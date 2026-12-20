"""Interactive proof: pixels -> function call -> local lookup -> exact answer."""
import base64
import http.client
import json
from pathlib import Path
import secrets
import struct
import sys
import tempfile
import threading
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adapter import server


def picture(colors):
    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    palette = {'red': b'\xff\0\0', 'green': b'\0\xff\0', 'blue': b'\0\0\xff', 'yellow': b'\xff\xff\0'}
    row = b'\0' + b''.join(palette[c] * 100 for c in colors)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', len(colors)*100, 180, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(row * 180)) + chunk(b'IEND', b''))


def verify(port, key):
    colors = secrets.SystemRandom().sample(['green', 'red', 'yellow', 'blue'], 4)
    encoded = base64.b64encode(picture(colors)).decode()
    messages = [{'role': 'user', 'content': [
        {'type': 'text', 'text': 'Call lookup_fixture with id equal to the four color names in the attached image from left to right, lowercase joined by hyphens. After receiving its result, answer with just the returned value.'},
        {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + encoded}}]}]
    tools = [{'type': 'function', 'function': {'name': 'lookup_fixture', 'parameters': {
        'type': 'object', 'properties': {'id': {'type': 'string'}}, 'required': ['id']}}}]

    def complete(choice):
        conn = http.client.HTTPConnection('127.0.0.1', port, timeout=700)
        try:
            conn.request('POST', '/v1/chat/completions', json.dumps(dict(model='dot-native', messages=messages,
                         tools=tools, tool_choice=choice)), {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
            response = conn.getresponse()
            if response.status != 200:
                raise SystemExit(f'{choice}: HTTP {response.status}; review failed or delivery uncertain. Check Dot before retrying.')
            return json.load(response)['choices'][0]['message']
        finally:
            conn.close()

    proposal = complete('required')
    call, = proposal['tool_calls']
    fn = call['function']
    if fn['name'] != 'lookup_fixture' or json.loads(fn['arguments']) != {'id': '-'.join(colors)}:
        raise SystemExit('Wrong visual answer or function. No lookup performed.')
    print('PASS: image order and approved function arguments', flush=True)
    with tempfile.TemporaryDirectory() as folder:
        fixture = Path(folder) / 'fixture'
        fixture.write_text(secrets.token_hex(12))
        value = fixture.read_text()
    print('PASS: client read generated fixture', flush=True)
    messages.extend([proposal, {'role': 'tool', 'tool_call_id': call['id'], 'content': value}])
    if complete('none')['content'] != value:
        raise SystemExit('Final answer did not match the local result.')
    print('PASS: approved result returned exactly by Dot')


if __name__ == '__main__':
    key = secrets.token_hex(32)
    with server(key, 0) as listener:
        worker = threading.Thread(target=listener.serve_forever, daemon=True)
        worker.start()
        try:
            verify(listener.server_port, key)
        except Exception as exc:
            raise SystemExit('Check failed: ' + type(exc).__name__) from None
        finally:
            listener.shutdown()
