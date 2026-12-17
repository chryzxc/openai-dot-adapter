"""Wake the ChatGPT dot by posting one fixed message into its chat. Standard library only.

Safety limits, enforced in code rather than by configuration:
  * One host: https://chatgpt.com, TLS verified, redirects refused so the token is never re-sent elsewhere.
  * Two calls only: GET /backend-api/tbo (find the dot's chat room) and
    POST /backend-api/messaging/rooms/<room>/messages (send the wake text).
  * The text is the constant WAKE_TEXT, or TASK_TEXT with one bridge task id that must match TASK_ID;
    callers cannot send anything else.
  * Login files are read, never written or refreshed. Tokens never appear in return values or logs.
"""
import base64
import json
import os
import re
import ssl
import time
import urllib.error
import urllib.request
import uuid

HOST = 'https://chatgpt.com'
WAKE_TEXT = 'Check the Hermes queue now and process every queued task.'
# Naming the task lets the dot claim it at once instead of listing first. list_tasks returns every task's
# full payload, so skipping it saves a round trip and the dot reading the whole request twice.
TASK_TEXT = ('Check the Hermes queue now: task {id} is waiting. Call claim_task with task_id "{id}" right away '
             '(no need to list first), follow its instructions and complete it. Then process any other queued task.')
TASK_ID = re.compile(r'^task_[0-9a-f]{32}$')
_ROOM = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._~-]{0,199}$')
_TIMEOUT = 20


class WakeError(RuntimeError):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        raise WakeError('chatgpt.com answered with a redirect; refusing to follow it')


_OPENER = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ssl.create_default_context()),
                                      _NoRedirect())


def _hermes_home():
    return os.environ.get('HERMES_HOME') or os.path.expanduser('~/.hermes')


def _claims(token):
    try:
        part = token.split('.')[1]
        return json.loads(base64.urlsafe_b64decode(part + '=' * (-len(part) % 4)))
    except Exception:
        return {}


def _account_of(claims):
    return (claims.get('https://api.openai.com/auth') or {}).get('chatgpt_account_id')


def _load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _credential():
    """Return (access_token, account_id) for the dot's ChatGPT account, choosing the freshest valid token.

    The account is the one Codex is signed in to (~/.codex/auth.json) unless DOT_WAKE_ACCOUNT_ID names
    another. Hermes's own openai-codex credentials for the same account are also considered, because
    Hermes refreshes them; nothing is ever written back.
    """
    codex_home = os.environ.get('CODEX_HOME') or os.path.expanduser('~/.codex')
    codex = ((_load(os.path.join(codex_home, 'auth.json')) or {}).get('tokens') or {})
    account = os.environ.get('DOT_WAKE_ACCOUNT_ID') or codex.get('account_id')
    tokens = [codex.get('access_token')]
    pool = ((_load(os.path.join(_hermes_home(), 'auth.json')) or {}).get('credential_pool') or {})
    tokens += [e.get('access_token') for e in pool.get('openai-codex') or [] if isinstance(e, dict)]
    best = None
    for tok in tokens:
        if not isinstance(tok, str) or tok.count('.') != 2:
            continue
        c = _claims(tok)
        acct = _account_of(c)
        if not account:
            account = acct
        if acct != account or c.get('exp', 0) < time.time() + 120:
            continue
        if best is None or c['exp'] > best[1]:
            best = (tok, c['exp'])
    if not account or best is None:
        raise WakeError('no unexpired ChatGPT login for the dot account (open Codex once to refresh it)')
    return best[0], account


def _request(method, path, token, account, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(HOST + '/backend-api' + path, data=data, method=method, headers={
        'Accept': 'application/json',
        'User-Agent': 'hermes-openai-dot/0.3',
        **({'Content-Type': 'application/json'} if data else {}),
    })
    req.add_unredirected_header('Authorization', f'Bearer {token}')
    req.add_unredirected_header('ChatGPT-Account-Id', account)
    try:
        with _OPENER.open(req, timeout=_TIMEOUT) as resp:
            status, raw = resp.status, resp.read(1_000_000)
    except urllib.error.HTTPError as e:
        status, raw = e.code, b''
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise WakeError(f'network error: {getattr(e, "reason", e)}') from None
    if status == 401:
        raise WakeError('ChatGPT login rejected (401); open Codex once to refresh it')
    if status not in (200, 201):
        raise WakeError(f'{method} {path.split("/")[1]} failed with HTTP {status}')
    try:
        return json.loads(raw or b'null')
    except ValueError:
        raise WakeError(f'{method} returned non-JSON') from None


def _room(token, account):
    cache = os.path.join(_hermes_home(), 'plugin-data', 'openai-dot', 'wake-room.json')
    saved = _load(cache) or {}
    if saved.get('account') == account and _ROOM.match(str(saved.get('room', ''))):
        return saved['room'], cache
    items = (_request('GET', '/tbo', token, account) or {}).get('items') or []
    want = os.environ.get('DOT_WAKE_DOT_ID')
    dots = [d for d in items if isinstance(d, dict) and (not want or d.get('id') == want)]
    if len(dots) != 1:
        raise WakeError(f'expected one dot on the account, found {len(dots)}; set DOT_WAKE_DOT_ID')
    room = dots[0].get('messaging_room_id')
    if not isinstance(room, str) or not _ROOM.match(room):
        raise WakeError('the dot has no chat room yet; send it one message in ChatGPT first')
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    fd = os.open(cache, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump({'account': account, 'room': room}, f)
    return room, cache


def wake_text(task_id=None):
    """The message to send: TASK_TEXT for a well-formed bridge task id, otherwise WAKE_TEXT."""
    if isinstance(task_id, str) and TASK_ID.match(task_id):
        return TASK_TEXT.format(id=task_id)
    return WAKE_TEXT


def wake(task_id=None):
    """Post the wake text to the dot's chat. Returns None on success; raises WakeError with a token-free reason."""
    token, account = _credential()
    room, cache = _room(token, account)
    rid = str(uuid.uuid4())
    body = {'content': {'text': wake_text(task_id), 'attachments': []}, 'request_id': rid,
            'idempotency_token': rid, 'timezone_offset_min': -time.localtime().tm_gmtoff // 60}
    try:
        _request('POST', f'/messaging/rooms/{room}/messages', token, account, body)
    except WakeError as e:
        if 'HTTP 404' in str(e):  # room changed: forget it so the next wake looks it up again
            try:
                os.remove(cache)
            except OSError:
                pass
        raise


if __name__ == '__main__':
    try:
        wake()
        print('sent')
    except WakeError as e:
        raise SystemExit(f'failed: {e}')
