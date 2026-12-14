from .celery_settings import *
from .common import *
from .common import DATABASES, DEBUG
from .elasticsearch_settings import *
from .external_resource_settings import *
from .nees_settings import *
from .rt_settings import *

SILENCED_SYSTEM_CHECKS = ["captcha.recaptcha_test_key_error"]


# reduced subset excludes CMS/template middleware
MIDDLEWARE = (
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "designsafe.apps.token_access.middleware.TokenAuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "designsafe.apps.auth.middleware.TapisTokenRefreshMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "impersonate.middleware.ImpersonateMiddleware",
)

if DEBUG:
    DATABASES["default"]["OPTIONS"] = {
        "pool": {
            "min_size": 4,
            "max_size": 40,
        }
    }
# ROOT_URLCONF = "designsafe.urls_api"
