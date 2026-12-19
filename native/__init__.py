"""Optional native chat provider. The pool marker is not a credential."""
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

    def seed_pool_credentials(self, *, suppressed_sources, explicitly_configured):
        source = 'dot-local-session'
        if source in suppressed_sources:
            return []
        return [dict(source=source, access_token='local-session-marker',
                     base_url=self.base_url, label='Local Dot session')]


profile = NativeProfile(name='openai-dot-native', display_name='Dot Native (shared chat only)',
                        description='Latest text only, shared ChatGPT Dot room. No Hermes tools.',
                        auth_type='api_key', api_mode='chat_completions', env_vars=('DOT_NATIVE_SESSION',),
                        base_url='https://dot.invalid', fallback_models=('dot-native',),
                        supports_health_check=False)
profile.strict_client = True
profile.supports_streaming = False
register_provider(profile)
