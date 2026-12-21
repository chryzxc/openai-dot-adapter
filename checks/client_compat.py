"""Optional isolated client checks. Dot answers are fixtures, not live sends."""

import sys, os, json, threading, tempfile, subprocess, secrets

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import adapter
from unittest.mock import patch

key = secrets.token_hex(32)
srv = adapter.server(key, 0)
url = "http://127.0.0.1:%d/v1" % srv.server_port
threading.Thread(target=srv.serve_forever, daemon=True).start()


def answer(prompt, *a, **kw):
    return '{"answer":"DOT_FIXTURE"}' if "JSON only" in prompt else "DOT_FIXTURE"


with patch("dotnative.ask", side_effect=answer) as mock:
    if "sdk" in sys.argv:
        import openai, anthropic

        o = openai.OpenAI(base_url=url, api_key=key, max_retries=0)
        a = anthropic.Anthropic(base_url=url[:-3], api_key=key, max_retries=0)
        params = dict(
            model="dot-native",
            messages=[dict(role="user", content="hello")],
            max_tokens=50,
        )
        assert (
            o.chat.completions.create(**params).choices[0].message.content
            == "DOT_FIXTURE"
        )
        assert a.messages.create(**params).content[0].text == "DOT_FIXTURE"
        assert (
            o.responses.create(model="dot-native", input="hello").output_text
            == "DOT_FIXTURE"
        )
        with o.responses.stream(model="dot-native", input="hello") as stream:
            assert stream.get_final_response().output_text == "DOT_FIXTURE"
        with a.messages.stream(**params) as stream:
            assert stream.get_final_message().content[0].text == "DOT_FIXTURE"
        print("SDK text PASS", mock.call_count)
        with patch("dotagent.review") as review:
            mock.side_effect = ['{"name":"lookup","arguments":{"id":"test"}}'] * 2
            schema = dict(type="object", properties={"id": dict(type="string")})
            with o.responses.stream(
                model="dot-native",
                input="lookup",
                tools=[dict(type="function", name="lookup", parameters=schema)],
            ) as stream:
                call = stream.get_final_response().output[0]
                assert call.name == "lookup" and json.loads(call.arguments) == {
                    "id": "test"
                }
            with a.messages.stream(
                **params, tools=[dict(name="lookup", input_schema=schema)]
            ) as stream:
                block = stream.get_final_message().content[0]
                assert block.name == "lookup" and block.input == {"id": "test"}
            assert review.call_count == 2
            print("SDK tool stream PASS")
    else:
        with tempfile.TemporaryDirectory() as td:
            config = {
                "provider": {
                    "dotlocal": {
                        "npm": "@ai-sdk/openai-compatible",
                        "name": "Dot",
                        "options": {"baseURL": url, "apiKey": "{env:DOT_ADAPTER_KEY}"},
                        "models": {"dot-native": {"name": "Dot Native"}},
                    }
                },
                "permission": {"*": "deny"},
                "enabled_providers": ["dotlocal"],
            }
            env = dict(
                PATH=os.environ["PATH"],
                HOME=td,
                XDG_DATA_HOME=td + "/data",
                XDG_CONFIG_HOME=td + "/config",
                XDG_CACHE_HOME=td + "/cache",
                DOT_ADAPTER_KEY=key,
                OPENCODE_CONFIG_CONTENT=json.dumps(config),
                OPENCODE_DISABLE_MODELS_FETCH="1",
                OPENCODE_DISABLE_AUTOUPDATE="1",
            )
            out = subprocess.run(
                [
                    "opencode",
                    "run",
                    "--pure",
                    "--title",
                    "Dot test",
                    "-m",
                    "dotlocal/dot-native",
                    "--format",
                    "json",
                    "Say hello",
                ],
                env=env,
                cwd=td,
                capture_output=True,
                text=True,
                timeout=120,
            )
            print(
                "OpenCode", out.returncode, mock.call_count, "DOT_FIXTURE" in out.stdout
            )
            if out.returncode or not mock.called or "DOT_FIXTURE" not in out.stdout:
                sys.exit("OpenCode did not return the fixture")
