"""Optional native chat provider. Only the installer opts a profile in."""
import os
import threading
from pathlib import Path

from providers import register_provider
from providers.base import ProviderProfile
from . import dotnative, sessions


class NativeClient(dotnative.Client):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._sessions = sessions.Sessions()
        self._busy = threading.Lock()

    def create(self, **kw):
        if not self._busy.acquire(blocking=False):
            raise dotnative.DotError("Another request is active on this client", 400)
        guard = dotnative.dotagent.no_dialogs
        try:
            token = guard.set(self.auto_images and self.auto_tools)
            try:
                response = self._sessions.exchange(None, kw, owner=self)
            finally:
                guard.reset(token)
            return iter([response]) if kw.get("stream") else response
        finally:
            self._busy.release()

    @property
    def auto_tools(self):
        home = Path(os.environ.get('HERMES_HOME') or Path.home()/'.hermes')
        return (home/'plugin-data/openai-dot-native/auto-tools').is_file()

    @property
    def auto_images(self):
        home = Path(os.environ.get('HERMES_HOME') or Path.home()/'.hermes')
        return (home/'plugin-data/openai-dot-native/auto-images').is_file()


class NativeProfile(ProviderProfile):
    def create_client(self, **kwargs):
        return NativeClient(**kwargs)

    def fetch_models(self, **kwargs):
        return ['dot-native']

    def get_model_context_length(self, model):
        # Local transcript only: Dot receives a bounded projection, not history.
        return 128000


profile = NativeProfile(name='openai-dot-native', display_name='Dot Native (shared chat)',
                        description='Shared Dot room with reviewed client calls and macOS image sharing or local OCR.',
                        auth_type='api_key', api_mode='chat_completions', env_vars=('DOT_NATIVE_SESSION',),
                        base_url='https://dot.invalid', fallback_models=('dot-native',),
                        supports_health_check=False)
profile.strict_client = True
profile.supports_streaming = False
register_provider(profile)