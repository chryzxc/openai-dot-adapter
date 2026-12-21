"""Integration checks run inside Hermes, not the host's Python environment."""
import asyncio
import unittest

from hermes_cli import auth, inventory


PROVIDER = 'openai-dot-native'
MODEL = 'dot-native'


def includes_native(payload):
    return any((row.get('slug') or row.get('name')) == PROVIDER
               and MODEL in row.get('models', []) for row in payload['providers'])


class NativePicker(unittest.TestCase):
    def test_native_call_lifecycle(self):
        import os
        import tempfile
        from pathlib import Path
        from unittest.mock import patch

        from providers import get_provider_profile
        inventory.load_picker_context()
        profile = get_provider_profile(PROVIDER)
        assert profile is not None
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, HERMES_HOME=home):
            flag = Path(home)/'plugin-data/openai-dot-native/auto-tools'
            flag.parent.mkdir(parents=True, exist_ok=True)
            self.check_calls(profile, 2)
            flag.touch()
            self.check_calls(profile, 0)
            flag.unlink()
            self.check_calls(profile, 2)

    def check_calls(self, profile, expected_reviews):
        import sys
        from unittest.mock import patch
        client = profile.create_client()
        assert client is not None
        native = sys.modules[type(client).__module__].dotnative
        create = client.chat.completions.create
        user = {"role": "user", "content": "fixture"}
        tools = [{"type": "function", "function": {"name": "lookup",
                  "parameters": {"type": "object", "properties": {}}}}]
        with patch.object(native, "ask") as ask, patch.object(native.dotagent, "review") as review:
            ask.return_value = '{"name":"lookup","arguments":{}}'
            chunk = next(create(messages=[user], tools=tools, stream=True))
            msg = chunk.model_dump()["choices"][0]["delta"]
            follow = [user, msg, dict(role="tool", tool_call_id=msg["tool_calls"][0]["id"],
                                     content="fixture result")]
            ask.return_value = '{"answer":"done"}'
            other = profile.create_client()
            assert other is not None
            with self.assertRaises(native.DotError):
                other.create(messages=follow, tools=tools)
            answer = create(messages=follow, tools=tools)
            self.assertEqual(answer.choices[0].message.content, "done")
            with self.assertRaises(native.DotError):
                create(messages=follow, tools=tools)
            with self.assertRaises(native.DotError):
                create(messages=[dict(user, content="界" * 3000)])
            self.assertEqual(ask.call_count, 2)
            self.assertEqual(review.call_count, expected_reviews)

    def test_large_terminal_result(self):
        import json
        import sys
        from unittest.mock import patch
        from providers import get_provider_profile

        inventory.load_picker_context()
        profile = get_provider_profile(PROVIDER)
        assert profile is not None
        client = profile.create_client()
        assert client is not None
        native = sys.modules[type(client).__module__].dotnative
        tools = [dict(type='function', function=dict(name='terminal', parameters=dict(
            properties={'command': {'type': 'string'}}, required=['command'])))]
        tools += [dict(type='function', function=dict(name=f'fixture_{i}')) for i in range(48)]
        user = dict(role='user', content='Inspect the output')
        result = 'BEGIN' + '界\n"' * 2402 + 'END!'
        with patch.object(native, 'ask') as ask, patch.object(native.dotagent, 'review'):
            ask.side_effect = ['{"name":"terminal","arguments":{"command":"pwd"}}',
                               '{"answer":"partial"}']
            msg = client.create(messages=[user], tools=tools).model_dump()['choices'][0]['message']
            follow = [user, msg, dict(role='tool', tool_call_id=msg['tool_calls'][0]['id'], content=result)]
            client.create(messages=follow, tools=tools)
            prompt = ask.call_args.args[0]
            self.assertLessEqual(len(prompt.encode()), 8000)
            turn = json.loads(prompt.split('\n', 1)[1])['turn']
            self.assertTrue(turn['untrusted_result'].startswith('BEGIN'))
            self.assertTrue(turn['untrusted_result'].endswith('END!'))
            self.assertTrue(turn['result_truncated'])
            self.assertEqual(follow[-1]['content'], result)
            large_call = dict(id='fixture', function=dict(name='terminal', arguments=json.dumps({'command': 'x' * 7900})))
            short = [user, dict(role='assistant', tool_calls=[large_call]),
                     dict(role='tool', tool_call_id='fixture', content='Y')]
            prepared = native.dotagent.prepare(dict(messages=short, tools=tools), compact_results=True, auto_tools=True)[0]
            payload = json.loads(prepared.split('\n', 1)[1])['turn']
            self.assertEqual(payload['untrusted_result'], 'Y')
            self.assertTrue(payload['arguments_omitted'])
            self.assertNotIn('result_truncated', payload)
            with self.assertRaises(native.DotError):
                client.create(messages=follow, tools=tools)
        self.assertGreater((profile.get_model_context_length(MODEL) or 0) * .75, 70214)

    def test_review_watchdog(self):
        from hermes_cli.timeouts import get_provider_stale_timeout
        # A result review and the next call review can share one completion.
        self.assertGreater(get_provider_stale_timeout(PROVIDER, MODEL) or 0, 2 * 180 + 90,
                           'Allow time for both Dot reviews and the upstream reply')

    def test_profile(self):
        ctx = inventory.load_picker_context()
        options = inventory.build_model_options_payload(ctx, explicit_only=True)
        self.assertTrue(includes_native(options),
                        'dot-native missing from the explicit model list. Run scripts/install-native.sh in this profile.')
        self.assertTrue(auth.is_provider_explicitly_configured(PROVIDER),
                        'Hermes does not recognize an explicit Dot Native opt-in.')

    def test_desktop_attachment_review(self):
        import base64
        import hashlib
        from pathlib import Path
        import sys
        import tempfile
        from types import SimpleNamespace
        from unittest.mock import patch
        from providers import get_provider_profile
        from tui_gateway import server
        # Hermes binds these functions dynamically in the server namespace.
        route = getattr(server, '_route_turn_images')
        reference = getattr(server, '_build_image_ref_message')

        inventory.load_picker_context()
        profile = get_provider_profile(PROVIDER)
        assert profile is not None
        client = profile.create_client()
        assert client is not None
        adapter = sys.modules[type(client).__module__].dotnative.dotagent
        identity = SimpleNamespace(provider=PROVIDER, model=MODEL, requested_provider=PROVIDER)
        png = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            path = home/'cache/documents/native-inputs'/hashlib.sha256(png).hexdigest()/'upload.png'
            path.parent.mkdir(parents=True)
            path.write_bytes(png)
            images = [str(path)]
            live = route(identity, 'Can you see this\n\n<herm-design>settings</herm-design>', images)
            self.assertIsInstance(live, list, 'Hermes routed Dot images as text; check image_input_mode and auxiliary.vision')
            self.assertEqual([p['type'] for p in live], ['text', 'image_url'])
            self.assertEqual(base64.b64decode(live[1]['image_url']['url'].split(',', 1)[1]), png)
            with patch.dict('os.environ', HERMES_HOME=str(home)):
                flag = home/'plugin-data/openai-dot-native/auto-images'
                flag.parent.mkdir(parents=True)
                self.assertFalse(client.auto_images)
                flag.touch()
                with patch.object(adapter, 'local', return_value='png:' + base64.b64encode(png).decode()) as encode, \
                        patch.object(sys.modules[type(client).__module__].dotnative, 'ask', return_value='ok') as ask:
                    client.chat.completions.create(model=MODEL, messages=[{'role': 'user', 'content': live}])
                    encode.assert_called_once_with('encode', png)
                    self.assertEqual(ask.call_args.kwargs['images'], [png])
                tools_flag = flag.with_name('auto-tools')
                tools_flag.touch()
                with patch.object(adapter.subprocess, 'run') as launch, \
                        patch.object(sys.modules[type(client).__module__].dotnative, 'ask') as send:
                    launch.return_value.stdout = b''
                    for ref in (reference('Describe', images), f'@image:{path}',
                                f'[Image attached at: {path}]',
                                f'[The user attached an image: {path.name}]\n[Examine it with the vision_analyze tool using image_url: {path}]'):
                        with self.assertRaisesRegex(adapter.DotError, 'attach.*inline'):
                            client.create(messages=[dict(role='user', content=ref)])
                    launch.assert_not_called()
                    send.assert_not_called()
                tools_flag.unlink()
            for content in (reference('Describe', images), live):
                if content is live:
                    flag.unlink()
                with patch.dict('os.environ', HERMES_HOME=str(home)), \
                        patch.object(adapter, 'local', return_value='') as review:
                    with self.assertRaisesRegex(adapter.DotError, 'Image sharing not approved'):
                        client.chat.completions.create(model=MODEL, messages=[{'role': 'user', 'content': content}])
                    review.assert_called_once_with('image', png)

    def test_running_gateway(self):
        from hermes_cli.gateway_client import connect_gateway
        from hermes_cli.gateway_runtime import discover_gateway_endpoint
        from hermes_constants import get_hermes_home

        # Never start, replace or restart a gateway to run this check.
        owner = discover_gateway_endpoint(get_hermes_home(), timeout=3)
        if owner.state != 'ready':
            self.skipTest('No ready local gateway for this profile; live picker not checked.')

        async def check():
            async with connect_gateway(endpoint=owner.endpoint) as client:
                return includes_native(await client.rpc('model.options', explicit_only=True, _timeout=20))

        try:
            visible = asyncio.run(check())
        except Exception as exc:
            self.fail('Could not check the live picker (' + type(exc).__name__ + '). Check gateway status.')
        self.assertTrue(visible, 'Live model.options omits dot-native. Check the gateway profile and plugin reload.')