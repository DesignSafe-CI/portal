from django.conf import settings
from django.contrib.messages.api import get_messages
from django.contrib.messages.constants import DEFAULT_LEVELS
from django.db import OperationalError, connection


def analytics(request):
    """
    Use the variables returned in this function to
    render your Google Analytics tracking code template.
    """
    context = {}
    ga_prop_id = getattr(settings, "GOOGLE_ANALYTICS_PROPERTY_ID", False)
    if not settings.DEBUG and ga_prop_id:
        context["GOOGLE_ANALYTICS_PROPERTY_ID"] = ga_prop_id
    return context


def messages(request):
    """
    Same as the default messages middleware, but it is duplicate-message aware,
    preventing duplicate messages with the same content from being displayed.

    Args:
        request:

    Returns:
        a dict of messages to be added to the context
    """
    msgs = []
    unique_msgs = []
    for m in get_messages(request):
        if m.message not in msgs:
            msgs.append(m.message)
            unique_msgs.append(m)

    return {
        "messages": unique_msgs,
        "DEFAULT_MESSAGE_LEVELS": DEFAULT_LEVELS,
    }


def debug(request):
    context = {}
    if settings.DEBUG:
        context["debug"] = True
    if settings.RENDER_REACT:
        context["react_flag"] = True
    context["ds_environment"] = settings.DESIGNSAFE_ENVIRONMENT
    return context


def site_verification(request):
    context = {}
    google_verification_id = getattr(settings, "GOOGLE_SITE_VERIFICATION_ID", False)
    if google_verification_id:
        context["GOOGLE_SITE_VERIFICATION_ID"] = google_verification_id
    return context


def tas_homedir(request):
    """Retrieve user's TAS homedir."""
    if getattr(settings, "TEST", None) or not request.user.is_authenticated:
        return {}
    try:
        profile = request.user.profile
    except OperationalError:
        # Retry if connection is already closed (https://code.djangoproject.com/ticket/36027)
        connection.close()
        profile = request.user.profile

    return {"tas_homedir": profile.get_homedir()}


def recaptcha_config(request):
    """Provide reCAPTCHA public key for frontend"""
    key = getattr(settings, "RECAPTCHA_PUBLIC_KEY", None) or ""
    enterprise_site_key = getattr(settings, "RECAPTCHA_ENTERPRISE_SITE_KEY", "") or ""
    return {
        "RECAPTCHA_PUBLIC_KEY": key,
        "RECAPTCHA_ENTERPRISE_SITE_KEY": enterprise_site_key,
    }
