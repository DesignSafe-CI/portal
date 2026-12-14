import logging

logger = logging.getLogger(__name__)


def on_impersonate_session_begin(
    sender, impersonator, impersonating, request, **kwargs
):
    """Receiver to handle the impersonate.signals.session_begin signal"""
    try:
        logger.info("Beginning impersonation session for %s", impersonating)
        impersonating.tapis_oauth.refresh_tokens()
    except Exception:
        logger.exception("Unable to refresh tokens for user %s", impersonating)
