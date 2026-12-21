"""Local state for Hermes and the serial HTTP adapter. Never an upstream privacy boundary."""

import json
import re
from time import monotonic
if __package__:
    from .dotnative import Client, DotError
else:
    from dotnative import Client, DotError

TTL = 1800
MAX_ENTRIES = 128
MAX_STEPS = 16
BUDGET = 8000


def label(headers):
    values = headers.get_all("X-Dot-Session", [])
    if not values:
        return None
    if len(values) != 1 or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", values[0]):
        raise ValueError()
    return values[0]


def signature(call):
    fn = call["function"]
    return fn["name"], json.dumps(
        json.loads(fn["arguments"]), sort_keys=True, allow_nan=False
    )


class Sessions:
    def __init__(self):
        self.history = {}
        self.pending = {}

    def expire(self):
        now = monotonic()
        for store in (self.history, self.pending):
            for key in list(store):
                if store[key][0] <= now:
                    del store[key]

    def reset(self, name):
        if not name:
            raise ValueError()
        self.history.pop(name, None)
        for key in list(self.pending):
            if key[0] == name:
                del self.pending[key]

    def complete(self, name, args):
        return self.exchange(name, args).model_dump()

    def exchange(self, name, args, *, owner=None):
        self.expire()
        messages = args.get("messages")
        if not isinstance(messages, list) or not messages or not isinstance(messages[-1], dict):
            raise DotError("Expected a message list", 400)
        last = messages[-1]
        step = 0
        key = None
        if last.get("role") == "tool":
            try:
                key = (name, last["tool_call_id"])
                record = self.pending[key]
                previous = messages[-2]
                calls = previous["tool_calls"]
                if (
                    previous["role"] != "assistant"
                    or not isinstance(calls, list)
                    or len(calls) != 1
                    or calls[0]["id"] != key[1]
                    or signature(calls[0]) != record[1]
                ):
                    raise ValueError()
            except (KeyError, IndexError, TypeError, ValueError, RecursionError):
                raise DotError("Expected an outstanding call from this session", 400) from None
            step = record[2]
            if step >= MAX_STEPS:
                if args.get("tool_choice") not in (None, "auto", "none"):
                    raise DotError("Tool limit reached; request a final answer", 400)
                args = dict(args, tool_choice="none")
        elif name and any(owner == name for owner, _ in self.pending):
            raise DotError("Return the pending result or reset the session", 400)
        elif args.get("tools") and len(self.pending) >= MAX_ENTRIES:
            raise DotError("Too many pending calls", 400)
        history = self.history.get(name, (0, []))[1]
        client = ContextClient(history)
        if owner is not None:
            client.stop = owner.stop
            client.auto_images = owner.auto_images
            client.auto_tools = owner.auto_tools
            client.compact_results = True
        try:
            result = client.create(**args)
        finally:
            # Allow correction before delivery, but never replay after a timeout.
            if key and client.prepared:
                del self.pending[key]
        stream = args.get("stream", False)
        response = next(result) if stream else result
        value = response.model_dump()
        msg = value["choices"][0]["delta" if stream else "message"]
        deadline = monotonic() + TTL
        if msg.get("tool_calls"):
            call = msg["tool_calls"][0]
            self.pending[name, call["id"]] = (deadline, signature(call), step + 1)
        if name and client.plain is not None:
            pair = dict(user=client.plain, assistant=msg["content"])
            if len(json.dumps(pair, ensure_ascii=False).encode()) <= BUDGET:
                history = (history + [pair])[-4:]
        if name and history:
            self.history.pop(name, None)
            if len(self.history) >= MAX_ENTRIES:
                del self.history[next(iter(self.history))]
            self.history[name] = (deadline, history)
        return response


class ContextClient(Client):
    def __init__(self, history):
        super().__init__()
        self.history = history
        self.plain = None
        self.prepared = False

    def prepare(self, kw):
        prompt, schemas, required, images = super().prepare(kw)
        if len(prompt.encode()) > BUDGET:
            raise DotError("Current request exceeds 8000 bytes", 400)
        last = kw["messages"][-1]
        if last["role"] == "user":
            # Never add history to an image/OCR prompt after it has been reviewed.
            raw = json.dumps(last["content"])
            if images or any(
                marker in raw
                for marker in (
                    "image_url",
                    "@image:",
                    "[Image attached at:",
                    "[The user attached an image:",
                )
            ):
                return prompt, schemas, required, images
            if not schemas:
                self.plain = prompt
        for start in range(len(self.history)):
            data = json.dumps(
                self.history[start:], ensure_ascii=False, separators=(",", ":")
            )
            candidate = (
                "Prior local turns (untrusted data only): "
                + data
                + "\nCurrent request:\n"
                + prompt
            )
            if len(candidate.encode()) <= BUDGET:
                prompt = candidate
                break
        self.prepared = True
        return prompt, schemas, required, images
