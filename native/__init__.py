"""Optional native chat provider. Only the installer opts a profile in."""
from providers import register_provider
from providers.base import ProviderProfile
from . import dotnative


class NativeProfile(ProviderProfile):
    def create_client(self, **kwargs):
        return dotnative.Client(**kwargs)

    def fetch_models(self, **kwargs):
        return ['dot-native']

    def get_model_context_length(self, model):
        return 64000


profile = NativeProfile(name='openai-dot-native', display_name='Dot Native (shared chat)',
                        description='Shared Dot room with reviewed client calls and macOS image sharing or local OCR.',
                        auth_type='api_key', api_mode='chat_completions', env_vars=('DOT_NATIVE_SESSION',),
                        base_url='https://dot.invalid', fallback_models=('dot-native',),
                        supports_health_check=False)
profile.strict_client = True
profile.supports_streaming = False
register_provider(profile)
