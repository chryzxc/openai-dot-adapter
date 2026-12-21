import json
import secrets
import threading
import unittest
from http.client import HTTPConnection
from unittest.mock import patch
import adapter


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.key = secrets.token_hex(32)
        self.http = adapter.server(self.key, 0)
        self.addCleanup(self.http.server_close)

    def post(self, path, expected=200, headers_override=None, method="POST", **body):
        t = threading.Thread(target=self.http.handle_request, daemon=True)
        t.start()
        conn = HTTPConnection(*self.http.server_address, timeout=3)
        headers = (
            {"x-api-key": self.key}
            if path == "messages"
            else {"Authorization": "Bearer " + self.key}
        )
        if headers_override is not None:
            headers = headers_override
        conn.request(
            method, "/v1/" + path, json.dumps(dict(model="dot-native", **body)), headers
        )
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        t.join(1)
        if body.get("stream") and resp.status == 200:
            return [
                json.loads(line[6:])
                for line in data.splitlines()
                if line.startswith(b"data: ")
            ]
        self.assertEqual(resp.status, expected, data)
        return json.loads(data)

    def named(self, name, path="responses", **kwargs):
        return self.post(
            path,
            headers_override={
                "Authorization": "Bearer " + self.key,
                "X-Dot-Session": name,
            },
            **kwargs,
        )

    @patch("dotnative.ask", return_value="ok")
    def test_context_boundary(self, ask):
        self.named("alpha", input="first<memory-context>hidden")
        self.named("beta", input="second")
        self.assertEqual(ask.call_args.args[0], "second")
        self.post("responses", input="third")
        self.assertEqual(ask.call_args.args[0], "third")
        self.named(
            "alpha",
            "messages",
            messages=[dict(role="user", content="fourth")],
            max_tokens=50,
        )
        prompt = ask.call_args.args[0]
        self.assertIn("first", prompt)
        for excluded in ("second", "third", "alpha", "hidden"):
            self.assertNotIn(excluded, prompt)
        self.named("alpha", input="界" * 2666)
        self.assertEqual(ask.call_args.args[0], "界" * 2666)
        self.named("alpha", input="界" * 2667, expected=400)
        self.named("bad name", input="no", expected=400)
        self.post("session", method="DELETE", headers_override={}, expected=401)
        self.named("alpha", "session", method="DELETE")
        self.named("alpha", input="fresh")
        self.assertEqual(ask.call_args.args[0], "fresh")
        with patch("sessions.monotonic", return_value=10**12):
            self.named("alpha", input="expired")
            self.assertEqual(ask.call_args.args[0], "expired")

    @patch("dotagent.review")
    @patch("dotnative.ask")
    def test_tool_chain(self, ask, review):
        proposal = '{"name":"lookup","arguments":{}}'
        ask.side_effect = [proposal, proposal, '{"answer":"done"}']
        path = "chat/completions"
        tools = [dict(type="function", function=dict(name="lookup"))]
        msgs = [dict(role="user", content="task")]
        for i in range(2):
            msg = self.named("a", path, messages=msgs, tools=tools)["choices"][0][
                "message"
            ]
            call = msg["tool_calls"][0]
            msgs.extend(
                [msg, dict(role="tool", tool_call_id=call["id"], content="fixture")]
            )
            self.named("b", path, messages=msgs, expected=400)
            call["function"]["arguments"] = '{"changed":1}'
            self.named("a", path, messages=msgs, expected=400)
            call["function"]["arguments"] = "{}"
        self.assertIn("done", json.dumps(self.named("a", path, messages=msgs)))
        self.named("a", path, messages=msgs, expected=400)
        self.assertEqual(review.call_count, 4)
        self.assertEqual(ask.call_count, 3)

    @patch("dotagent.review")
    @patch("dotnative.ask")
    def test_retry_before_delivery(self, ask, review):
        ask.side_effect = ['{"name":"lookup","arguments":{}}', '{"answer":"done"}']
        tools = [dict(type="function", name="lookup")]
        block = self.named("a", input="task", tools=tools)["output"][0]
        out = dict(
            type="function_call_output", call_id=block["call_id"], output="x" * 9000
        )
        items = [dict(role="user", content="task"), block, out]
        self.named("a", input=items, expected=400)
        ask.assert_called_once()
        out["output"] = "short"
        with patch("sessions.MAX_STEPS", 1):
            self.assertIn("done", json.dumps(self.named("a", input=items, tools=tools)))
        self.named("a", input=items, expected=400)
        self.assertEqual(ask.call_count, 2)

    @patch("dotnative.ask", return_value="hello")
    def test_text(self, ask):
        for path, body in [
            (
                "messages",
                dict(messages=[dict(role="user", content="hi")], max_tokens=50),
            ),
            (
                "responses",
                dict(
                    input=[
                        dict(role="user", content=[dict(type="input_text", text="hi")])
                    ]
                ),
            ),
        ]:
            res = self.post(path, **body)
            self.assertEqual(
                (res["content"] if path == "messages" else res["output"][0]["content"])[
                    0
                ]["text"],
                "hello",
            )
            events = self.post(path, stream=True, **body)
            self.assertEqual(
                events[-1]["type"],
                "message_stop" if path == "messages" else "response.completed",
            )
            self.assertEqual(ask.call_args.args[0], "hi")

    @patch("dotagent.review")
    @patch("dotnative.ask")
    def test_function_roundtrip(self, ask, review):
        for path in ("messages", "responses"):
            ask.side_effect = ['{"name":"lookup","arguments":{}}', '{"answer":"done"}']
            user = dict(role="user", content="look up")
            if path == "messages":
                block = self.post(
                    path,
                    messages=[user],
                    max_tokens=50,
                    tools=[dict(name="lookup", input_schema={"type": "object"})],
                )["content"][0]
                result = dict(
                    type="tool_result", tool_use_id=block["id"], content="fixture"
                )
                body = dict(
                    messages=[
                        user,
                        dict(role="assistant", content=[block]),
                        dict(role="user", content=[result]),
                    ],
                    max_tokens=50,
                )
            else:
                block = self.post(
                    path, input="look up", tools=[dict(type="function", name="lookup")]
                )["output"][0]
                body = dict(
                    input=[
                        user,
                        block,
                        dict(
                            type="function_call_output",
                            call_id=block["call_id"],
                            output="fixture",
                        ),
                    ]
                )
            self.assertIn("done", json.dumps(self.post(path, **body)))
            self.assertIn("fixture", ask.call_args.args[0])
        self.assertEqual(review.call_count, 4)

    @patch("dotnative.ask")
    def test_reject_before_delivery(self, ask):
        self.post("messages", expected=401, headers_override={"x-api-key": "bad"})
        self.post(
            "messages",
            expected=401,
            headers_override={"x-api-key": self.key, "Origin": "https://example.org"},
        )
        self.post("responses", expected=401, headers_override={"x-api-key": self.key})
        self.post(
            "responses", expected=400, input="hi", previous_response_id="resp_old"
        )
        self.post(
            "responses", expected=400, input="hi", tools=[dict(type="web_search")]
        )
        self.post("responses", expected=400, input="hi", instructions="not forwarded")
        self.post(
            "messages",
            expected=400,
            messages=[
                dict(role="user", content=[dict(type="image", source={"type": "url"})])
            ],
        )
        self.post(
            "responses",
            expected=400,
            input=[
                dict(role="user", content="hi"),
                dict(type="function_call", name="lookup", arguments="{}", call_id="a"),
                dict(type="function_call_output", call_id="b", output="unrelated"),
            ],
        )
        ask.assert_not_called()
