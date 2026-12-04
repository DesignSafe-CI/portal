import json
import logging

import networkx as nx
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.shortcuts import resolve_url
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.generic.base import TemplateView, View

from designsafe.apps.api.exceptions import ApiException
from designsafe.apps.api.publications_v2.models import Publication
from designsafe.apps.notifications.views import get_number_unread_notifications
from designsafe.libs.common.decorators import profile
from designsafe.libs.elasticsearch.docs.publication_legacy import (
    BaseESPublicationLegacy,
)

logger = logging.getLogger(__name__)

# from https://docs.mlcommons.org/croissant/docs/croissant-spec-1.1.html#appendix-1-json-ld-context
dataset_context = (
    {
        "@language": "en",
        "@vocab": "https://schema.org/",
        "sc": "https://schema.org/",
        "cr": "http://mlcommons.org/croissant/",
        "rai": "http://mlcommons.org/croissant/RAI/",
        "dct": "http://purl.org/dc/terms/",
        "annotation": "cr:annotation",
        "arrayShape": "cr:arrayShape",
        "citeAs": "cr:citeAs",
        "column": "cr:column",
        "conformsTo": "dct:conformsTo",
        "containedIn": "cr:containedIn",
        "data": {"@id": "cr:data", "@type": "@json"},
        "dataType": {"@id": "cr:dataType", "@type": "@vocab"},
        "equivalentProperty": "cr:equivalentProperty",
        "examples": {"@id": "cr:examples", "@type": "@json"},
        "excludes": "cr:excludes",
        "extract": "cr:extract",
        "field": "cr:field",
        "fileProperty": "cr:fileProperty",
        "fileObject": "cr:fileObject",
        "fileSet": "cr:fileSet",
        "format": "cr:format",
        "includes": "cr:includes",
        "isArray": "cr:isArray",
        "isLiveDataset": "cr:isLiveDataset",
        "jsonPath": "cr:jsonPath",
        "key": "cr:key",
        "md5": "cr:md5",
        "parentField": "cr:parentField",
        "recordSet": "cr:recordSet",
        "references": "cr:references",
        "regex": "cr:regex",
        "readLines": "cr:readLines",
        "sdVersion": "cr:sdVersion",
        "separator": "cr:separator",
        "source": "cr:source",
        "subField": "cr:subField",
        "transform": "cr:transform",
        "unArchive": "cr:unArchive",
        "value": "cr:value",
    },
)

LICENSE_MAP = {
    "Open Data Commons Attribution": "https://opendatacommons.org/licenses/by/",
    "Open Data Commons Public Domain Dedication": "https://opendatacommons.org/licenses/pddl/1-0/",
    "Creative Commons Attribution": "https://creativecommons.org/licenses/by/4.0/",
    "Creative Commons Public Domain Dedication": "https://creativecommons.org/publicdomain/zero/1.0/",
    "3-Clause BSD License": "https://opensource.org/license/bsd-3-clause/",
}


def check_scholar_meta():
    """
    Integration test utility to confirm that valid Scholar/Dataset metadata can
    be generated for all publications.
    """
    for pub in Publication.objects.all():
        get_google_scholar_context(pub.project_id)


def get_google_scholar_context(project_id):
    """Get context info for Google Scholar/Datacite"""
    pub = Publication.objects.get(project_id=project_id)
    pub_tree = nx.node_link_graph(pub.tree)
    published_ents = [
        node
        for node in pub_tree.successors("NODE_ROOT")
        if not pub_tree.nodes[node]["value"].get("tombstoned")
    ]

    scholar_meta = {}
    scholar_meta["keywords"] = ", ".join(pub.value.get("keywords", []))
    scholar_meta["citation_keywords"] = pub.value.get("keywords", [])
    scholar_meta["entities"] = []

    pi_members = [
        u for u in pub.value.get("users", []) if u.get("role") in ("pi", "co_pi")
    ]
    dataset_creators = [
        {
            "@type": "Person",
            "givenName": u.get("fname"),
            "familyName": u.get("lname"),
            "name": f"{u.get('fname')} {u.get('lname')}",
            # Add ORCID ID if it exists and is not the string "None"
            **(
                {"@id": f"https://orcid.org/{u.get('orcidId')}"}
                if u.get("orcidId", "None") != "None"
                else {}
            ),
        }
        for u in pi_members
    ]

    dataset_json_ld = {
        "@context": dataset_context,
        "@type": "Dataset",
        "conformsTo": "http://mlcommons.org/croissant/1.1",
        "name": pub.value.get("title"),
        "description": pub.value.get("description"),
        "url": f"https://www.designsafe-ci.org/data/browser/public/designsafe.storage.published/{pub.project_id}",
        "isAccessibleForFree": True,
        "license": LICENSE_MAP.get(pub.value.get("license"), pub.value.get("license")),
        "keywords": pub.value.get("keywords"),
        "creator": dataset_creators,
        "hasPart": [],
        "datePublished": pub.created.isoformat(),
    }

    for ent in published_ents:
        ent_meta = pub_tree.nodes[ent]
        entity_scholar_data = {
            "title": ent_meta["value"]["title"],
            "description": ent_meta["value"].get("description"),
            "doi": next(iter(ent_meta["value"].get("dois", [])), None),
            "authors": ent_meta["value"].get("authors", []),
            "publication_date": ent_meta["publicationDate"],
        }
        scholar_meta["entities"].append(entity_scholar_data)

        part_json_ld = {"@type": "Dataset"}
        part_json_ld["name"] = ent_meta["value"].get("title")
        part_json_ld["description"] = ent_meta["value"].get("description")
        part_json_ld["keywords"] = ent_meta["value"].get("keywords")
        part_json_ld["version"] = ent_meta.get("version")
        part_json_ld["license"] = LICENSE_MAP.get(
            pub.value.get("license"), pub.value.get("license")
        )
        part_json_ld["url"] = (
            f"https://www.designsafe-ci.org/data/browser/public/designsafe.storage.published/{pub.project_id}/#detail-f{ent_meta['uuid']}"
        )
        part_json_ld["funder"] = []
        for funder in ent_meta["value"].get("fundingReferences", []):
            part_json_ld["funder"].append(
                {"@type": "Organization", "name": funder.get("name")}
            )

        part_json_ld["creator"] = []
        institutions = set()
        for author in ent_meta["value"].get("authors", []):
            part_json_ld["creator"].append(
                {
                    "@type": "Person",
                    "givenName": author.get("fname"),
                    "familyName": author.get("lname"),
                    "name": f"{author.get('fname')} {author.get('lname')}",
                }
            )
            institutions.add(author.get("inst"))

        for inst in institutions:
            part_json_ld["creator"].append({"@type": "Organization", "name": inst})
        if ent_meta["value"].get("dois"):
            part_json_ld["citation"] = (
                f"https://doi.org/{ent_meta['value'].get('dois')[0]}"
            )

        dataset_json_ld["hasPart"].append(part_json_ld)

    pub_title = pub.value["title"]
    return scholar_meta, [dataset_json_ld], pub_title


class BasePublicTemplate(TemplateView):
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["unreadNotifications"] = 0
        return context


class DataDepotView(BasePublicTemplate):
    """
    Primary Data Depot View
    """

    @staticmethod
    def login_redirect(request):
        path = request.get_full_path()
        resolved_login_url = resolve_url(settings.LOGIN_URL)
        from django.contrib.auth.views import redirect_to_login

        return redirect_to_login(path, resolved_login_url)

    @profile
    @method_decorator(ensure_csrf_cookie)
    def dispatch(self, request, *args, **kwargs):
        try:
            return super().dispatch(request, *args, **kwargs)
        except PermissionDenied:
            return DataDepotView.login_redirect(request)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        logger.info("Get context Data")

        if self.request.user.is_authenticated:
            context["angular_init"] = json.dumps(
                {
                    "authenticated": True,
                }
            )
        else:
            context["angular_init"] = json.dumps(
                {
                    "authenticated": False,
                }
            )

        return context


class DataBrowserTestView(BasePublicTemplate):
    def login_rediect(self, request):
        path = request.get_full_path()
        resolved_login_url = resolve_url(settings.LOGIN_URL)
        from django.contrib.auth.views import redirect_to_login

        return redirect_to_login(path, resolved_login_url)

    @method_decorator(ensure_csrf_cookie)
    def dispatch(self, request, *args, **kwargs):
        try:
            return super(BasePublicTemplate, self).dispatch(request, *args, **kwargs)
        except PermissionDenied:
            return self.login_rediect(request)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        logger.info("Get context Data")

        context["unreadNotifications"] = get_number_unread_notifications(self.request)

        resource = kwargs.pop("resource", None)
        if resource is None:
            if self.request.user.is_authenticated:
                resource = "agave"
            else:
                resource = "public"

        fm_cls = lookup_file_manager(resource)  # noqa
        if fm_cls is None:
            raise Http404("Unknown resource")

        file_path = kwargs.pop("file_path", None)
        try:
            fm = fm_cls(self.request.user)
            if not fm.is_search(file_path):
                listing = fm.listing(file_path)
            else:
                d = {}
                d.update(kwargs)
                d.update(self.request.GET.dict())
                listing = fm.search(**d)

        except ApiException as e:
            fm = None
            action_url = e.extra.get("action_url", None)
            action_label = e.extra.get("action_label", None)
            if action_url is None and e.response.status_code == 403:
                action_url = "{}?next={}".format(reverse("login"), self.request.path)
                action_label = "Log in"
            listing = {
                "source": resource,
                "id": file_path,
                "_error": {
                    "status": e.response.status_code,
                    "message": e.response.reason,
                    "action_url": action_url,
                    "action_label": action_label,
                },
            }

        sources_api = SourcesApi()  # noqa
        source_id = resource
        if source_id == "agave":
            if fm is not None and fm.is_shared(file_path):
                source_id = "$share"
            else:
                source_id = "mydata"
        current_source = sources_api.get(source_id)
        sources_list = sources_api.list()
        context["angular_init"] = json.dumps(
            {
                "currentSource": current_source,
                "sources": sources_list,
                "listing": listing,
                "state": {
                    "search": fm.is_search(file_path) if fm is not None else False
                },
            }
        )
        return context


class FileMediaView(View):
    systems_mappings = {
        "designsafe.storage.default": "shared",
        "designsafe.storage.published": "published",
        "designsafe.storage.community": "community",
        "nees.public": "public/projects",
    }
    corral = "/corral-repl/tacc/NHERI/"

    def get_system_dirname(self, system_id):
        dirname = self.systems_mappings.get(system_id)
        if dirname is None and system_id.startswith("project-"):
            prjuuid = system_id.replace("project-", "")
            dirname = f"projects/{prjuuid}"

        return dirname

    def get(self, request, file_mgr_name, system_id, file_path):
        if (
            file_mgr_name not in ["public", "community"]
            and not request.user.is_authenticated
        ):
            raise Http404("Resource not Found")

        filename = file_path.rsplit("/", 1)[1]
        filepath = f"{self.corral}/{self.get_system_dirname(system_id)}/{file_path}"
        response = HttpResponse()
        response["Content-Disposition"] = f"attachment; filename={filename}"
        response["X-Accel-Redirect"] = f"/internal-resource/{filepath}"
        return response


class DataDepotPublishedView(TemplateView):
    """Data Depot view for published projects.

    This view will be used when a user goes directly to a published project.
    """

    template_name = "data/data_depot.html"

    @method_decorator(ensure_csrf_cookie)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """
        Update context data to add publication.
        """
        context = super().get_context_data(**kwargs)
        try:
            scholar_context, datacite_context, title = get_google_scholar_context(
                kwargs["project_id"]
            )
            context["dc_context"] = [json.dumps(ctx) for ctx in datacite_context]
            context["scholar_context"] = scholar_context
            context["citation_title"] = f"{kwargs['project_id']} | {title}"
        except Exception:
            # If we can't generate DataCite JSON, render the page without meta tags.
            logger.exception("Unable to render LD+JSON metadata")

        if self.request.user.is_authenticated:
            context["angular_init"] = json.dumps(
                {
                    "authenticated": True,
                }
            )
        else:
            context["angular_init"] = json.dumps(
                {
                    "authenticated": False,
                }
            )
        return context


class DataDepotLegacyPublishedView(TemplateView):
    """Data Depot view for published projects.

    This view will be used when a user goes directly to a legacy published project.
    """

    template_name = "data/data_depot.html"

    @method_decorator(ensure_csrf_cookie)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Update context data to add publication."""
        context = super().get_context_data(**kwargs)
        logger.info("Get context Data")
        nees_id = kwargs["project_id"].strip(".groups").strip("/")
        logger.debug("nees_id: %s", nees_id)
        pub = BaseESPublicationLegacy(nees_id=nees_id)
        logger.debug("pub: %s", pub.to_dict())
        context["neesId"] = nees_id.split("/")[0]
        context["citation_title"] = pub.title
        context["citation_date"] = getattr(pub, "startDate", "")
        experiments = pub.experiments
        if experiments and len(experiments):
            context["doi"] = getattr(pub.experiments[0], "doi", "")
            exp_users = [getattr(exp, "creators", []) for exp in experiments]
            users = [user for users in exp_users for user in users]
            context["authors"] = [
                {
                    "full_name": "{last_name}, {first_name}".format(
                        last_name=getattr(user, "lastName", ""),
                        first_name=getattr(user, "firstName", ""),
                    ),
                    "institution": "",
                }
                for user in users
            ]
        context["publication"] = pub
        context["description"] = pub.description

        if self.request.user.is_authenticated:
            context["angular_init"] = json.dumps(
                {
                    "authenticated": True,
                }
            )
        else:
            context["angular_init"] = json.dumps(
                {
                    "authenticated": False,
                }
            )
        return context
