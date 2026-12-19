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
