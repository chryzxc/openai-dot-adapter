"""OpenAI dot — use a ChatGPT dot as a Hermes model through a self-hosted dot2api bridge.

Hermes keeps its tools: each turn becomes one dot2api task carrying the conversation and tool list; the dot
answers with the next tool calls (which Hermes runs here, on this machine) or the final reply.
"""
from providers import register_provider
from providers.base import ProviderProfile

try:
    from . import dotclient as _dotclient
except ImportError:  # flat import path used by tests
    import dotclient as _dotclient


class OpenAIDotProfile(ProviderProfile):
    def create_client(self, **client_kwargs):
        return _dotclient.Client(**client_kwargs)

    def fetch_models(self, **kwargs):
        return ['dot']

    def get_model_context_length(self, model):
        # dot2api caps each task at 128 KiB of JSON; the client trims to fit, so advertise a matching window.
        return 64_000


def classify_api_error(error, **_):
    if type(error).__name__ != 'DotError':
        return None
    code = getattr(error, 'status_code', None)
    if code in (401, 403):
        return {'reason': 'auth', 'retryable': False, 'should_fallback': True}
    if code == 413:
        return {'reason': 'context_overflow', 'retryable': False, 'should_fallback': True}
    if code in (502, 503, 504):
        return {'reason': 'server_error', 'retryable': True, 'should_fallback': True}
    return None


profile = OpenAIDotProfile(
    name='openai-dot',
    display_name='OpenAI dot',
    description='A ChatGPT dot as the model, through your self-hosted dot2api bridge; Hermes runs the tools',
    api_mode='chat_completions',
    auth_type='api_key',
    env_vars=('DOT2API_API_KEY',),
    base_url='http://127.0.0.1:8788',
    base_url_env_var='DOT2API_BASE_URL',
    supports_health_check=False,
    fallback_models=('dot',),
    classify_api_error=classify_api_error,
)
profile.strict_client = True
profile.supports_streaming = False
register_provider(profile)
