import json
import logging
from hashlib import sha256

import httpx2
from asgiref.sync import async_to_sync, sync_to_async
from boxsdk.exception import BoxOAuthException
from django.conf import settings
from django.http import JsonResponse
from django.views.generic import View
from dropbox.exceptions import AuthError as DropboxAuthError
from google.auth.exceptions import GoogleAuthError
from requests.exceptions import HTTPError

from designsafe.apps.api.agave import service_account
from designsafe.apps.api.datafiles.handlers import (
    datafiles_get_handler,
    datafiles_get_handler_tapis_async,
    datafiles_post_handler,
    datafiles_put_handler,
    resource_expired_handler,
    resource_unconnected_handler,
)
from designsafe.apps.api.datafiles.models import (
    DataFilesSurveyCounter,
    DataFilesSurveyResult,
)
from designsafe.apps.api.datafiles.notifications import notify
from designsafe.apps.api.datafiles.operations.transfer_operations import (
    transfer,
    transfer_folder,
)
from designsafe.apps.api.exceptions import ApiException
from designsafe.apps.api.utils import get_client_ip
from designsafe.apps.api.views import BaseApiView
from designsafe.libs.common.utils import (
    check_group_membership_async,
)

logger = logging.getLogger(__name__)
metrics = logging.getLogger("metrics")


async def check_project_admin_group_async(user):
    """Check whether a user belongs to the Project Admin group"""
    return await check_group_membership_async(user, settings.PROJECT_ADMIN_GROUP)


def _get_user_client(user, token_attr):
    return getattr(user, token_attr).client


async def get_client_async(user, api, system=""):
    client_mappings = {
        "agave": "tapis_oauth",
        "tapis": "tapis_oauth",
        "shared": "tapis_oauth",
        "googledrive": "googledrive_user_token",
        "box": "box_user_token",
        "dropbox": "dropbox_user_token",
    }
    if (
        api == "tapis"
        and system.startswith("project-")
        and await check_project_admin_group_async(user)
    ):
        # Project admin users have full access to project systems.
        return service_account()
    return await sync_to_async(_get_user_client, thread_sensitive=True)(
        user, client_mappings[api]
    )


class DataFilesView(View):
    async def dispatch(self, request, *args, **kwargs):
        try:
            return await super().dispatch(request, *args, **kwargs)
        except ApiException as e:
            status = e.response.status_code or 400
            message = e.response.reason
            extra = e.extra
            if status != 404:
                logger.exception("%s: %s", message, e.response.text, extra=extra)
            else:
                logger.info("Error %s", message, exc_info=True, extra=extra)
            return JsonResponse({"message": message}, status=status)
        except Exception:  # pylint: disable=broad-except
            logger.exception("")
            return JsonResponse({"message": "Something went wrong here..."}, status=500)

    async def get(
        self, request, api, operation=None, scheme="private", system=None, path=""
    ):

        doi = request.GET.get("doi", None)

        metrics.info(
            "Data Depot",
            extra={
                "user": request.user.username,
                "sessionId": getattr(request.session, "session_key", ""),
                "operation": operation,
                "agent": request.META.get("HTTP_USER_AGENT"),
                "ip": get_client_ip(request),
                "info": {
                    "api": api,
                    "systemId": system,
                    "filePath": path,
                    "doi": doi,
                    "query": request.GET.dict(),
                },
            },
        )

        if request.user.is_authenticated:
            try:
                client = await get_client_async(request.user, api, system)
            except AttributeError:
                raise resource_unconnected_handler(api)
        elif (
            api in ("agave", "tapis")
            and system
            in (
                settings.COMMUNITY_SYSTEM,
                settings.PUBLISHED_SYSTEM,
                settings.NEES_PUBLIC_SYSTEM,
            )
            and scheme in ("public", "community")
        ):
            client = service_account()
        else:
            return JsonResponse(
                {"message": "Please log in to access this feature."}, status=403
            )

        try:
            session_key_hash = sha256(
                (request.session.session_key or "").encode()
            ).hexdigest()
            if api == "tapis":
                handler = datafiles_get_handler_tapis_async
            else:
                handler = sync_to_async(datafiles_get_handler)

            response = await handler(
                api,
                client,
                scheme,
                system,
                path,
                operation,
                tapis_tracking_id=f"portals.{session_key_hash}",
                username=request.user.username,
                **request.GET.dict(),
            )
            return JsonResponse(response)
        except (BoxOAuthException, DropboxAuthError, GoogleAuthError):
            raise resource_expired_handler(api)
        except (HTTPError, httpx2.HTTPStatusError) as e:
            return JsonResponse({"message": str(e)}, status=e.response.status_code)

    async def put(
        self, request, api, operation=None, scheme="private", system=None, path="/"
    ):

        body = json.loads(request.body)
        doi = request.GET.get("doi", None)

        metrics.info(
            "Data Depot",
            extra={
                "user": request.user.username,
                "sessionId": getattr(request.session, "session_key", ""),
                "operation": operation,
                "agent": request.META.get("HTTP_USER_AGENT"),
                "ip": get_client_ip(request),
                "info": {
                    "api": api,
                    "scheme": scheme,
                    "system": system,
                    "path": path,
                    "body": body,
                    "doi": doi,
                },
            },
        )

        client = None
        if request.user.is_authenticated:
            try:
                client = await get_client_async(request.user, api, system)
            except AttributeError:
                raise resource_unconnected_handler(api)

        try:
            session_key_hash = sha256(
                (request.session.session_key or "").encode()
            ).hexdigest()
            response = await sync_to_async(datafiles_put_handler)(
                api,
                request.user.username,
                client,
                scheme,
                system,
                path,
                operation,
                tapis_tracking_id=f"portals.{session_key_hash}",
                body=body,
            )
        except HTTPError as e:
            return JsonResponse({"message": str(e)}, status=e.response.status_code)

        return JsonResponse(response)

    # uploads come through here...
    async def post(
        self, request, api, operation=None, scheme="private", system=None, path="/"
    ):
        post_files = request.FILES.dict()
        post_body = request.POST.dict()
        metrics.info(
            "Data Depot",
            extra={
                "user": request.user.username,
                "sessionId": getattr(request.session, "session_key", ""),
                "operation": operation,
                "agent": request.META.get("HTTP_USER_AGENT"),
                "ip": get_client_ip(request),
                "info": {
                    "api": api,
                    "scheme": scheme,
                    "system": system,
                    "path": path,
                    "body": post_body,
                },
            },
        )

        if request.user.is_authenticated:
            try:
                client = await get_client_async(request.user, api, system)
            except AttributeError:
                raise resource_unconnected_handler(api)

        session_key_hash = sha256(
            (request.session.session_key or "").encode()
        ).hexdigest()
        response = await sync_to_async(datafiles_post_handler)(
            api,
            request.user.username,
            client,
            scheme,
            system,
            path,
            operation,
            tapis_tracking_id=f"portals.{session_key_hash}",
            body={**post_files, **post_body},
        )

        return JsonResponse(response)


class TransferFilesView(BaseApiView):
    def put(self, request, format):
        body = json.loads(request.body)

        metrics.info(
            "Data Depot",
            extra={
                "user": request.user.username,
                "sessionId": getattr(request.session, "session_key", ""),
                "operation": "transfer",
                "agent": request.META.get("HTTP_USER_AGENT"),
                "ip": get_client_ip(request),
                "info": {"body": body},
            },
        )

        src_client = async_to_sync(get_client_async)(request.user, body["src_api"])
        dest_client = async_to_sync(get_client_async)(request.user, body["dest_api"])

        notify(
            request.user.username, "transfer", "Copy operation has started.", "INFO", {}
        )
        try:
            if format == "folder":
                transfer_folder(src_client, dest_client, **body)
                notify(
                    request.user.username,
                    "transfer",
                    "Files were successfully copied.",
                    "SUCCESS",
                    {},
                )
                return JsonResponse({"success": True})
            else:
                transfer(src_client, dest_client, **body)
                notify(
                    request.user.username,
                    "transfer",
                    "Files were successfully copied.",
                    "SUCCESS",
                    {},
                )
                return JsonResponse({"success": True})
        except Exception as exc:
            notify(
                request.user.username,
                "transfer",
                "Copy operation has failed.",
                "ERROR",
                {},
            )
            logger.info(exc)
            raise


class MicrosurveyView(BaseApiView):
    def post(self, request):
        body = json.loads(request.body)
        survey_result = DataFilesSurveyResult(
            project_id=body.get("projectId"),
            comments=body.get("comments"),
            reasons=body.get("reasons"),
            professional_level=body.get("professionalLevel"),
            did_collect=body.get("didCollect"),
        )
        survey_result.save()

        return JsonResponse({"success": True})

    def put(self, request):
        counter = DataFilesSurveyCounter.objects.all()[0]
        counter.count += 1
        counter.save()
        return JsonResponse({"show": (counter.count % 7 == 0)})
