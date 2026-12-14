"""
Auth middleware
"""

import inspect
import logging

from asgiref.sync import markcoroutinefunction, sync_to_async
from django.contrib.auth import logout
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.http import HttpResponseRedirect
from django.urls import reverse
from tapipy.errors import BaseTapyException

from designsafe.apps.auth.models import TapisOAuthToken

logger = logging.getLogger(__name__)


class TapisTokenRefreshMiddleware:
    sync_capable = True
    async_capable = True

    def __init__(self, get_response):
        self.get_response = get_response
        self.is_async = inspect.iscoroutinefunction(get_response)

        if self.is_async:
            self.process_request_async = sync_to_async(
                self.process_request,
                thread_sensitive=True,
            )
            markcoroutinefunction(self)

    def __call__(self, request):
        if self.is_async:
            return self.__acall__(request)

        response = self.process_request(request)
        if response is not None:
            return response
        return self.get_response(request)

    async def __acall__(self, request):
        response = await self.process_request_async(request)
        if response is not None:
            return response
        return await self.get_response(request)

    def process_request(self, request):
        login_url = reverse("login")
        if request.path.startswith("/static/") or request.path in {
            reverse("logout"),
            reverse("login"),
            login_url,
        }:
            return None

        # Resolving request.user or its related token can hit the database,
        # so do both here, not in __acall__.
        user = request.user
        if not user.is_authenticated:
            return None

        try:
            token = user.tapis_oauth
        except ObjectDoesNotExist:
            logger.warning("User %s is missing a Tapis OAuth token", user.pk)
        else:
            if not token.expired:
                return None

            try:
                with transaction.atomic():
                    latest_token = TapisOAuthToken.objects.select_for_update().get(
                        user=user
                    )
                    if latest_token is not None and latest_token.expired:
                        latest_token.refresh_tokens()
            except BaseTapyException:
                # The atomic block has exited before we log out.
                logger.exception("Tapis token refresh failed for user %s", user.pk)
                return None
            except Exception:
                logger.exception("Unhandled exception in token refresh.")
                return None
            else:
                if latest_token is not None:
                    # Replace the cached relation on this request's user.
                    user.tapis_oauth = latest_token
                    return None

                logger.warning("Tapis OAuth token disappeared for user %s", user.pk)

        logout(request)
        return HttpResponseRedirect(login_url)
