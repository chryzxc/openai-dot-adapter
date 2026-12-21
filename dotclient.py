"""OpenAI dot as a Hermes model, through a dot2api task queue.

The dot never sees Hermes' tools natively: each turn is one dot2api task whose payload carries the
conversation and the tool list, and whose instructions ask for a JSON result naming the next tool calls
or the final answer. Hermes runs the tools itself and sends the results back as the next turn.
"""
import copy
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
import uuid
from types import SimpleNamespace

try:
    from . import dotwake as _dotwake
except ImportError:  # flat import path used by tests
    import dotwake as _dotwake

# dot2api rejects an operation input over 128 KiB; stay under it with room for the JSON envelope.
INPUT_BUDGET = 120_000
TERMINAL = {'completed', 'failed', 'cancelled', 'expired'}

INSTRUCTIONS = """You are the model behind an agent harness (Hermes). You do not act yourself: the harness runs tools for you.

payload.messages is the conversation, oldest first; follow its system messages. payload.tools lists the tools the harness can run (name, description, JSON Schema parameters). Messages with role "tool" are results of tools you asked for earlier.

Decide the next step and complete this task with a JSON object result, nothing else:
- To use tools: {"tool_calls": [{"name": "<tool name>", "arguments": {...}}], "content": "<optional short note>"}
- To answer: {"content": "<final reply to the user>"}

Use only tool names from payload.tools, with arguments matching their schema. Several independent calls may go in one list. Do not use your own connected apps or tools for this task; ask the harness instead."""


class Waker:
    """Wakes the dot by messaging its chat through dotwake (our own sender; unofficial ChatGPT backend).

    dot's own MCP Events wake-up pauses after one alert, so a task that sits in `queued` gets a nudge.
    One nudge wakes the dot for the whole queue, so nudges are rate-limited across all Hermes processes
    with a shared timestamp file.
    """

    def __init__(self):
        mode = os.environ.get('DOT2API_WAKE', 'on').lower()
        self.enabled = mode not in ('0', 'off', 'false', 'no', 'none')
        self.grace = float(os.environ.get('DOT2API_WAKE_GRACE_SECONDS', '0'))
        self.interval = float(os.environ.get('DOT2API_WAKE_INTERVAL_SECONDS', '90'))  # per-task re-nudge
        self.cooldown = float(os.environ.get('DOT2API_WAKE_COOLDOWN_SECONDS', '30'))  # across processes
        self.max_per_task = int(os.environ.get('DOT2API_WAKE_MAX_PER_TASK', '4'))
        home = os.environ.get('HERMES_HOME') or os.path.expanduser('~/.hermes')
        self.stamp = os.path.join(home, 'plugin-data', 'openai-dot', 'wake.last')

    def nudge(self, task_id=None):
        """Send one wake message unless any process sent one within the cooldown. Never raises."""
        try:
            import fcntl  # Only the legacy bridge uses POSIX locks.
            os.makedirs(os.path.dirname(self.stamp), exist_ok=True)
            with open(self.stamp, 'a+') as f:
                fcntl.flock(f, fcntl.LOCK_EX)
                f.seek(0)
                try:
                    last = float(f.read().strip() or 0)
                except ValueError:
                    last = 0.0
                if time.time() - last < self.cooldown:
                    return 'recent'
                try:
                    _dotwake.wake(task_id)
                except _dotwake.WakeError as e:
                    return f'failed: {e}'
                f.seek(0)
                f.truncate()
                f.write(str(time.time()))
                return 'sent'
        except Exception as e:  # waking is best effort; the task still waits for its deadline
            return f'failed: {e}'


class DotError(RuntimeError):
    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code


class Object(SimpleNamespace):
    def model_dump(self, **_):
        def unpack(v):
            if isinstance(v, Object):
                return {k: unpack(x) for k, x in vars(v).items()}
            if isinstance(v, list):
                return [unpack(x) for x in v]
            return copy.deepcopy(v)
        return unpack(self)


def obj(value):
    if isinstance(value, dict):
        return Object(**{k: obj(v) for k, v in value.items()})
    if isinstance(value, list):
        return [obj(v) for v in value]
    return value


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict) and part.get('type') in ('text', 'input_text', 'output_text'):
                parts.append(part.get('text') or '')
            elif isinstance(part, dict):
                parts.append(f"[{part.get('type', 'attachment')} omitted: the dot receives text only]")
        return '\n'.join(parts)
    return '' if content is None else str(content)


def to_dot_messages(messages):
    """Hermes chat messages -> plain {role, content[, tool_calls|tool_call_id|name]} the dot reads."""
    out = []
    for m in messages:
        role = m.get('role')
        entry = {'role': 'system' if role == 'developer' else role, 'content': _text(m.get('content'))}
        if role == 'assistant' and m.get('tool_calls'):
            entry['tool_calls'] = [{'id': c.get('id'), 'name': c['function']['name'],
                                    'arguments': c['function'].get('arguments')} for c in m['tool_calls']]
        if role == 'tool':
            entry['tool_call_id'] = m.get('tool_call_id')
            if m.get('name'):
                entry['name'] = m['name']
        out.append(entry)
    return out


def short_description(text, limit=600):
    """First paragraph of a tool description, capped. Hermes' long descriptions are mostly usage notes."""
    return (text or '').split('\n\n')[0][:limit]


def to_dot_tools(tools, descriptions='compact'):
    """Hermes tool schemas -> {name, description, parameters}.

    descriptions: 'full' sends them unchanged, 'compact' (default) sends the first paragraph only,
    'none' drops them. A normal Hermes tool list is ~56 KB in full and ~39 KB compact, and the whole
    request must fit in dot2api's 128 KiB task input.
    """
    out = []
    for t in tools or ():
        fn = t.get('function', t)
        row = {'name': fn.get('name'), 'parameters': fn.get('parameters') or {}}
        if descriptions == 'full':
            row['description'] = fn.get('description') or ''
        elif descriptions != 'none':
            row['description'] = short_description(fn.get('description'))
        out.append(row)
    return out


def _size(value):
    return len(json.dumps(value).encode())  # dot2api measures the ASCII-escaped form


def fit(messages, tools):
    """Shrink the payload to dot2api's input limit: long tool outputs first, then descriptions, then old turns."""
    payload = {'messages': messages, 'tools': tools}
    budget = INPUT_BUDGET - len(INSTRUCTIONS.encode())
    if _size(payload) <= budget:
        return payload, None
    notes = []
    msgs = copy.deepcopy(messages)
    for cap in (8000, 2000, 500):
        for m in msgs[:-1]:
            if m['role'] == 'tool' and len(m['content']) > cap:
                m['content'] = m['content'][:cap] + f'\n[truncated {len(m["content"]) - cap} chars]'
        payload = {'messages': msgs, 'tools': tools}
        if _size(payload) <= budget:
            return payload, f'tool outputs capped at {cap} chars'
    notes.append('tool outputs capped')
    # Long tool descriptions are the bulk of Hermes' tool list; keep their first paragraph.
    tools = [dict(t, description=short_description(t.get('description'))) for t in tools]
    payload = {'messages': msgs, 'tools': tools}
    if _size(payload) <= budget:
        return payload, 'tool descriptions shortened'
    # Drop the oldest non-system turns; keep the system prompt and the latest exchange.
    system = [m for m in msgs if m['role'] == 'system']
    rest = [m for m in msgs if m['role'] != 'system']
    while len(rest) > 1 and _size({'messages': system + rest, 'tools': tools}) > budget:
        rest.pop(0)
        while rest and rest[0]['role'] == 'tool':  # never start on an orphan tool result
            rest.pop(0)
    payload = {'messages': system + rest, 'tools': tools}
    if _size(payload) <= budget:
        return payload, 'older turns dropped'
    for m in system:  # last resort: the system prompt itself
        over = _size(payload) - budget
        if over > 0 and len(m['content']) > over + 2000:
            m['content'] = m['content'][:len(m['content']) - over - 200] + '\n[system prompt truncated]'
    if _size(payload) > budget:
        raise DotError(f'Request is {_size(payload)} bytes; dot2api accepts at most {INPUT_BUDGET}', 413)
    return payload, 'system prompt truncated'


_FENCE = re.compile(r'^```(?:json)?\s*(.*?)\s*```$', re.S)


def parse_result(result, tool_names):
    """dot task result -> (content, [tool calls]). Accepts the object we asked for, or the same JSON as text."""
    if isinstance(result, str):
        text = result.strip()
        m = _FENCE.match(text)
        try:
            result = json.loads(m.group(1) if m else text)
        except ValueError:
            return result, []
        if not isinstance(result, dict):
            return text, []
    if not isinstance(result, dict):
        return json.dumps(result), []
    content = result.get('content')
    if content is None:
        content = result.get('text') or result.get('output')
    if content is not None and not isinstance(content, str):
        content = json.dumps(content)
    calls = []
    for raw in result.get('tool_calls') or ():
        if not isinstance(raw, dict):
            continue
        fn = raw.get('function') if isinstance(raw.get('function'), dict) else raw
        name, args = fn.get('name'), fn.get('arguments', {})
        if not isinstance(name, str) or (tool_names and name not in tool_names):
            # An invented tool reaches Hermes as text, which tells the dot on its next turn.
            content = ((content or '') + f'\n[dot asked for unknown tool {name!r}]').strip()
            continue
        if isinstance(args, str):
            try:
                args = json.loads(args) if args.strip() else {}
            except ValueError:
                pass
        calls.append({'id': f'call_{uuid.uuid4().hex[:24]}', 'type': 'function',
                      'function': {'name': name, 'arguments': args if isinstance(args, str) else json.dumps(args)}})
    return content, calls


class Client:
    def __init__(self, api_key=None, base_url=None, timeout=None, **_):
        if not api_key:
            raise DotError('DOT2API_API_KEY is not set (the caller key printed by `dot2api setup`)', 401)
        self.api_key = api_key
        self.base_url = (base_url or os.environ.get('DOT2API_BASE_URL') or '').rstrip('/')
        if self.base_url.endswith('/v1'):
            self.base_url = self.base_url[:-3]
        self.queue = os.environ.get('DOT2API_QUEUE', 'dot')
        self.descriptions = os.environ.get('DOT2API_TOOL_DESCRIPTIONS', 'compact').lower()
        if self.descriptions not in ('full', 'compact', 'none'):
            raise DotError("DOT2API_TOOL_DESCRIPTIONS must be 'full', 'compact' or 'none'", 400)
        self.poll = float(os.environ.get('DOT2API_POLL_SECONDS', '1'))
        self.wait = float(os.environ.get('DOT2API_WAIT_SECONDS', '900'))
        self._lock, self._live = threading.Lock(), {}
        self.waker = Waker()
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    # ── HTTP ──────────────────────────────────────────────────────────────
    def _call(self, method, path, body=None, timeout=30):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base_url + path, data=data, method=method, headers={
            'Authorization': f'Bearer {self.api_key}', 'Content-Type': 'application/json',
            'User-Agent': 'hermes-openai-dot/0.3'})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read() or b'null')
        except urllib.error.HTTPError as e:
            detail = e.read()[:500].decode(errors='replace')
            raise DotError(f'dot2api {method} {path} -> {e.code}: {detail}', e.code) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            raise DotError(f'dot2api unreachable at {self.base_url}: {e}', 503) from None

    def cancel(self):
        with self._lock:
            live = list(self._live)
        for task_id in live:
            try:
                self._call('POST', '/v1/tools/cancel_task', {'task_id': task_id, 'reason': 'cancelled by Hermes'})
            except DotError:
                pass

    def close(self):
        return None

    # ── Chat Completions surface ──────────────────────────────────────────
    def create(self, **kwargs):
        model = kwargs.get('model') or 'dot'
        tools = kwargs.get('tools') or []
        names = {t.get('function', t).get('name') for t in tools}
        payload, note = fit(to_dot_messages(kwargs.get('messages') or []), to_dot_tools(tools, self.descriptions))
        if note:
            payload['harness_note'] = f'Context trimmed to fit the bridge: {note}.'
        task = self._call('POST', '/v1/tasks', {
            'queue': self.queue, 'instructions': INSTRUCTIONS, 'payload': payload,
            'idempotency_key': f'hermes-{uuid.uuid4().hex}', 'max_attempts': 2,
            'ttl_seconds': max(60, int(self.wait) + 60)}).get('task') or {}
        task_id = task.get('id')
        if not task_id:
            raise DotError(f'dot2api returned no task id: {task}', 502)
        with self._lock:
            self._live[task_id] = True
        try:
            started = time.monotonic()
            deadline = started + self.wait
            nudges, next_wake = 0, started + self.waker.grace
            waking = None  # the wake runs in its own thread so a slow send never delays polling
            while task.get('status') not in TERMINAL:
                now = time.monotonic()
                if (task.get('status') == 'queued' and self.waker.enabled and nudges < self.waker.max_per_task
                        and now >= next_wake and not (waking and waking.is_alive())):
                    result = {}
                    waking = threading.Thread(target=lambda r=result: r.update(v=self.waker.nudge(task.get('id'))), daemon=True)
                    waking.start()
                    waking.join(0.05)  # 'recent' returns at once; a real send keeps running in the background
                    if result.get('v') == 'recent':  # another request just woke the dot; give it time
                        next_wake = now + 5
                    else:
                        nudges, next_wake = nudges + 1, now + self.waker.interval
                if time.monotonic() > deadline:
                    self.cancel_one(task_id)
                    raise DotError(f'dot did not answer task {task_id} within {int(self.wait)}s', 504)
                time.sleep(self.poll)
                try:
                    task = self._call('GET', f'/v1/tasks/{task_id}').get('task') or task
                except DotError as e:
                    # Bridge-side poll throttling is not a model failure: back off, keep waiting.
                    if getattr(e, 'status_code', None) == 429 or ' -> 429:' in str(e):
                        time.sleep(max(self.poll, 10))
                        continue
                    raise
        finally:
            with self._lock:
                self._live.pop(task_id, None)
        if task['status'] != 'completed':
            raise DotError(f"dot task {task_id} {task['status']}: {task.get('error') or 'no detail'}", 502)
        content, calls = parse_result(task.get('result'), names)
        message = {'role': 'assistant', 'content': content if (content or not calls) else None,
                   'tool_calls': calls or None}
        usage = {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
        finish = 'tool_calls' if calls else 'stop'
        response = obj({'id': task_id, 'object': 'chat.completion', 'created': int(time.time()), 'model': model,
                        'choices': [{'index': 0, 'finish_reason': finish, 'message': message}], 'usage': usage})
        if not kwargs.get('stream'):
            return response
        delta = {'role': 'assistant', 'content': message['content'],
                 'tool_calls': [dict(c, index=i) for i, c in enumerate(calls)] or None}
        return iter([obj({'id': task_id, 'object': 'chat.completion.chunk', 'model': model,
                          'choices': [{'index': 0, 'delta': delta, 'finish_reason': finish}], 'usage': usage})])

    def cancel_one(self, task_id):
        try:
            self._call('POST', '/v1/tools/cancel_task', {'task_id': task_id, 'reason': 'Hermes wait timed out'})
        except DotError:
            pass
