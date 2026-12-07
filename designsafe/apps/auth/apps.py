from django.apps import AppConfig

from designsafe.apps.auth.receivers import on_impersonate_session_begin


class DesignSafeAuthConfig(AppConfig):
    name = "designsafe.apps.auth"
    label = "designsafe_auth"
    verbose_name = "DesignSafe Authentication"

    def ready(self):
        from impersonate.signals import session_begin

        session_begin.connect(on_impersonate_session_begin)
