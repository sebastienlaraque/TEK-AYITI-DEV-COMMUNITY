"""Vues minces Projects."""

from typing import Any
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.domain.actor import Actor
from shared.interface.actor import actor_of
from shared.interface.audit import audit
from shared.interface.notify import notify

from ..application.use_cases import ProjectInput
from ..domain.model import Feedback, Project
from ..domain.ports import Owner
from ..infrastructure import container
from ..infrastructure.repositories import DjangoProjectRepository


class ProjectIn(serializers.Serializer):  # type: ignore[type-arg]
    title = serializers.CharField(max_length=200)
    summary = serializers.CharField(max_length=600)
    description = serializers.CharField(max_length=20_000, required=False, allow_blank=True, default="")
    repo_url = serializers.CharField(max_length=400, required=False, allow_blank=True, allow_null=True)
    demo_url = serializers.CharField(max_length=400, required=False, allow_blank=True, allow_null=True)
    tech = serializers.ListField(child=serializers.CharField(max_length=60), required=False, default=list, max_length=20)


class PublishIn(serializers.Serializer):  # type: ignore[type-arg]
    published = serializers.BooleanField()


class HiddenIn(serializers.Serializer):  # type: ignore[type-arg]
    hidden = serializers.BooleanField()


class FeedbackIn(serializers.Serializer):  # type: ignore[type-arg]
    body = serializers.CharField(max_length=6000)


def valid(cls: type[Any], request: Request) -> dict[str, Any]:
    ser = cls(data=request.data)
    ser.is_valid(raise_exception=True)
    return dict(ser.validated_data)


def _owner(o: Owner | None) -> dict[str, Any]:
    if o is None:
        return {"id": None, "full_name": "Compte supprimé", "role": "", "avatar_version": 0}
    return {"id": str(o.id), "full_name": o.full_name, "role": o.role, "avatar_version": o.avatar_version}


def _project(p: Project, me: Actor, owners: dict[UUID, Owner], starred: bool, *, full: bool = False) -> dict[str, Any]:
    out = {"id": str(p.id), "title": p.title, "summary": p.summary, "tech": p.tech, "status": p.status.value,
           "hidden": p.hidden, "owner": _owner(owners.get(p.owner_id)), "star_count": p.star_count,
           "feedback_count": p.feedback_count, "starred": starred, "updated_at": p.updated_at,
           "can_edit": p.is_owner(me) or me.is_admin, "can_moderate": me.is_staff,
           "repo_url": p.repo_url, "demo_url": p.demo_url}
    if full:
        out |= {"description": p.description, "created_at": p.created_at}
    return out


def _feedback(f: Feedback, me: Actor, owners: dict[UUID, Owner]) -> dict[str, Any]:
    return {"id": str(f.id), "author": _owner(owners.get(f.author_id)), "body": f.body, "created_at": f.created_at,
            "can_delete": f.author_id == me.id or me.is_admin}


def _full(request: Request, project_id: UUID) -> Response:
    a = actor_of(request)
    p, fb, starred = container.projects().get(a, project_id)
    owners = container.people.owners({p.owner_id} | {f.author_id for f in fb})
    return Response({**_project(p, a, owners, starred, full=True), "feedback": [_feedback(f, a, owners) for f in fb]})


class ProjectListView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        a = actor_of(request)
        q = request.query_params
        try:
            offset, limit = max(int(q.get("offset", 0)), 0), min(max(int(q.get("limit", 20)), 1), 50)
        except ValueError:
            offset, limit = 0, 20
        items, total, starred = container.projects().search(a, search=q.get("search"), tech=q.get("tech"),
                                                            mine=q.get("mine") == "1", offset=offset, limit=limit)
        owners = container.people.owners({p.owner_id for p in items})
        return Response({"count": total, "results": [_project(p, a, owners, p.id in starred) for p in items]})

    @extend_schema(request=ProjectIn, responses={201: dict})
    def post(self, request: Request) -> Response:
        p = container.projects().create(actor_of(request), ProjectInput(**valid(ProjectIn, request)))
        response = _full(request, p.id)
        response.status_code = status.HTTP_201_CREATED
        return response


class ProjectDetailView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request, project_id: UUID) -> Response:
        return _full(request, project_id)

    @extend_schema(request=ProjectIn, responses={200: dict})
    def put(self, request: Request, project_id: UUID) -> Response:
        container.projects().update(actor_of(request), project_id, ProjectInput(**valid(ProjectIn, request)))
        return _full(request, project_id)

    @extend_schema(responses={204: None})
    def delete(self, request: Request, project_id: UUID) -> Response:
        container.projects().delete(actor_of(request), project_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PublishView(APIView):
    @extend_schema(request=PublishIn, responses={200: dict})
    def post(self, request: Request, project_id: UUID) -> Response:
        container.projects().publish(actor_of(request), project_id, valid(PublishIn, request)["published"])
        return _full(request, project_id)


class HideView(APIView):
    @extend_schema(request=HiddenIn, responses={200: dict})
    def post(self, request: Request, project_id: UUID) -> Response:
        hidden = valid(HiddenIn, request)["hidden"]
        container.projects().set_hidden(actor_of(request), project_id, hidden)
        audit(request, "moderation.project", target_type="project", target_id=project_id, detail=f"hidden={hidden}")
        return _full(request, project_id)


class StarView(APIView):
    @extend_schema(request=None, responses={200: dict})
    def post(self, request: Request, project_id: UUID) -> Response:
        starred, count = container.projects().star(actor_of(request), project_id)
        return Response({"starred": starred, "star_count": count})


class FeedbackListView(APIView):
    @extend_schema(request=FeedbackIn, responses={201: dict})
    def post(self, request: Request, project_id: UUID) -> Response:
        a = actor_of(request)
        fb = container.projects().add_feedback(a, project_id, valid(FeedbackIn, request)["body"])
        p = DjangoProjectRepository().get(project_id)
        if p is not None:
            notify(p.owner_id, "project.feedback", f"Nouveau retour sur votre projet « {p.title} »", body=fb.body[:120],
                   link=f"/projets/{p.id}", request=request)
        return Response(_feedback(fb, a, container.people.owners({a.id})), status=status.HTTP_201_CREATED)


class FeedbackDetailView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request: Request, feedback_id: UUID) -> Response:
        container.projects().delete_feedback(actor_of(request), feedback_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
