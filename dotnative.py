"""Experimental text-only Dot transport. No tool execution, queue or bridge."""
import threading
import time
import uuid
from types import SimpleNamespace

try:
    from . import dotwake as auth
    from .dotclient import obj, DotError
except ImportError:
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


def ask(prompt, stop, wait=30):
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt.encode()) > 8000:
        raise DotError('Native Dot accepts one text message up to 8000 bytes', 400)
    token, account = auth._credential()
    room, _ = auth._room(token, account)
    path = f'/messaging/rooms/{room}/messages'
    tag = 'H' + uuid.uuid4().hex[:20] + ':'
    rid = str(uuid.uuid4())
    text = ('Text-only chat. Do not use tools or take actions. Start your reply with the exact prefix '
            + tag + ' followed by a space and your answer. Message:\n' + prompt)
    start = time.monotonic()
    if stop.is_set():
        raise DotError('Cancelled before sending', 400)
    sent = auth._request('POST', path, token, account, {
        'content': {'text': text, 'attachments': []}, 'request_id': rid,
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
    def __init__(self, **kwargs):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.stop = threading.Event()

    def cancel(self):
        self.stop.set()

    close = cancel

    def create(self, **kw):
        msgs = kw.get('messages') or []
        if not msgs or msgs[-1].get('role') != 'user':
            raise DotError('Native Dot is chat only', 400)
        prompt = msgs[-1]['content']
        if isinstance(prompt, list) and all(isinstance(b, dict) and b.get('type') == 'text' for b in prompt):
            prompt = '\n'.join(b['text'] for b in prompt)
        if isinstance(prompt, str):
            for marker in ('<herm-simulator-preference>', '<memory-context>', '[Herm settings changed]'):
                prompt = prompt.split(marker, 1)[0].strip()
            prompt = prompt.split('<EXTREMELY_IMPORTANT>', 1)[0].strip()
        answer = ask(prompt, self.stop)
        key = 'delta' if kw.get('stream') else 'message'
        result = obj({'id': 'chatcmpl-' + uuid.uuid4().hex, 'model': 'dot-native',
                      'object': 'chat.completion' + ('.chunk' if kw.get('stream') else ''),
                      'created': int(time.time()), 'usage': {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0},
                      'choices': [{'index': 0, 'finish_reason': 'stop', key: {
                          'role': 'assistant', 'content': answer, 'tool_calls': None}}]})
        return iter([result]) if kw.get('stream') else result
