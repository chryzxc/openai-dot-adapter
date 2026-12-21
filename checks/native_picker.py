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