"""Direct Dot messaging. No tool execution, queue or bridge."""
import json
import re
import urllib.request
import threading
import time
import uuid
from types import SimpleNamespace

try:
    from . import dotagent, dotwake as auth
    from .dotclient import obj, DotError
except ImportError:
    import dotagent
    import dotwake as auth
    from dotclient import obj, DotError


def extract(items, sent, tag):
    # Both sides have role=user. Require our exact sent message, a different
    # author, and an unpredictable reply prefix. Never take the last chat text.
    found = False
    for m in items:
        if m.get('id') == sent['id']:
            found = True
            continue
        if not found or m.get('deleted_at') or not m.get('account_user_id'):
            continue
        if m['account_user_id'] == sent['account_user_id']:
            continue
        text = (m.get('content') or {}).get('text')
        if isinstance(text, str) and text.startswith(tag) and text[len(tag):].strip():
            return text[len(tag):].strip()
    return None


def upload(room, token, account, data):
    dotagent.check(auth._ROOM.fullmatch(room) and data.startswith(b'\x89PNG\r\n\x1a\n') and len(data) <= 8000000)
    boundary = uuid.uuid4().hex
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="image.png"\r\n'
            'Content-Type: image/png\r\n\r\n').encode() + data + f'\r\n--{boundary}--\r\n'.encode()
    req = urllib.request.Request(auth.HOST + '/backend-api/messaging/rooms/' + room + '/files',
                                 data=body, headers={'Content-Type': 'multipart/form-data; boundary=' + boundary,
                                                     'Accept': 'application/json', 'User-Agent': 'hermes-openai-dot/0.4'})
    req.add_unredirected_header('Authorization', 'Bearer ' + token)
    req.add_unredirected_header('ChatGPT-Account-Id', account)
    try:
        with auth._OPENER.open(req, timeout=30) as resp:
            file_id = json.loads(resp.read(65536))['id']
        if isinstance(file_id, str) and re.fullmatch(r'[A-Za-z0-9._~-]{1,256}', file_id):
            return {'type': 'file', 'file_id': file_id}
    except (OSError, ValueError, TypeError, KeyError):
        pass
    raise DotError('Image upload unconfirmed; check Dot before retrying', 400)


def ask(prompt, stop, wait=30, images=(), *, proposals=False):
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt.encode()) > 8000:
        raise DotError('Native Dot accepts one text message up to 8000 bytes', 400)
    token, account = auth._credential()
    room, _ = auth._room(token, account)
    path = f'/messaging/rooms/{room}/messages'
    tag = 'H' + uuid.uuid4().hex[:20] + ':'
    rid = str(uuid.uuid4())
    attachments = []
    for data in images:
        if stop.is_set():
            raise DotError('Cancelled before upload', 400)
        attachments.append(upload(room, token, account, data))
    policy = ('The client runs listed functions after review. Never execute anything yourself. '
              'For tasks needing local work, propose the next listed function now, not advice. '
              'After each result continue until verified complete or blocked. Never claim unverified work. '
              if proposals else 'Do not use tools or take actions. ')
    text = (policy + 'Start your reply with the exact prefix '
            + tag + ' followed by a space and your answer. Message:\n' + prompt)
    start = time.monotonic()
    if stop.is_set():
        raise DotError('Cancelled before sending', 400)
    sent = auth._request('POST', path, token, account, {
        'content': {'text': text, 'attachments': attachments}, 'request_id': rid,
        'idempotency_token': rid, 'timezone_offset_min': -time.localtime().tm_gmtoff // 60})
    if not sent.get('id') or not sent.get('account_user_id') or sent.get('request_id') != rid:
        raise DotError('Unconfirmed Dot send; do not automatically resend', 400)
    while not stop.is_set() and time.monotonic() - start < wait:
        try:
            page = auth._request('GET', path + '?limit=20', token, account)
        except auth.WakeError as exc:
            if not str(exc).startswith('network error'):
                raise
            stop.wait(1)
            continue
        answer = extract(page['items'], sent, tag)
        if answer and not stop.is_set():
            return answer
        stop.wait(.5)
    raise DotError('Stopped waiting for a matching Dot reply; delivery may have occurred', 400)


class Client:
    auto_images = False
    auto_tools = False
    compact_results = False

    def __init__(self, **kwargs):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.stop = threading.Event()

    def cancel(self):
        self.stop.set()

    close = cancel

    def prepare(self, kw):
        return dotagent.prepare(kw, auto_images=self.auto_images, auto_tools=self.auto_tools,
                                compact_results=self.compact_results)

    def create(self, **kw):
        if self.stop.is_set():
            raise DotError('Cancelled before sending', 400)
        prompt, schemas, required, images = self.prepare(kw)
        options = {'wait': 90, 'images': images} if images else {}
        if schemas:
            options['proposals'] = True
        answer = ask(prompt, self.stop, **options)
        calls = None
        if schemas or kw['messages'][-1]['role'] == 'tool':
            answer, calls = dotagent.parse(answer, schemas, required, auto_tools=self.auto_tools)
        if self.stop.is_set():
            raise DotError('Cancelled before returning', 400)
        if calls and kw.get('stream'):
            calls[0]['index'] = 0
        key = 'delta' if kw.get('stream') else 'message'
        result = obj({'id': 'chatcmpl-' + uuid.uuid4().hex, 'model': 'dot-native',
                      'object': 'chat.completion' + ('.chunk' if kw.get('stream') else ''),
                      'created': int(time.time()), 'usage': {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0},
                      'choices': [{'index': 0, 'finish_reason': 'tool_calls' if calls else 'stop', key: {
                          'role': 'assistant', 'content': answer, 'tool_calls': calls}}]})
        return iter([result]) if kw.get('stream') else result