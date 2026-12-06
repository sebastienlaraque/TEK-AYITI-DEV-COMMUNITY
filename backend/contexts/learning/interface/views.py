"""Vues minces Learning."""

from typing import Any
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.interface.actor import actor_of
from shared.interface.audit import audit

from ..application.use_cases import UNSET
from ..domain.model import summarize
from ..infrastructure.container import learning
from . import serializers as s


def valid(cls: type[Any], request: Request) -> dict[str, Any]:
    ser = cls(data=request.data)
    ser.is_valid(raise_exception=True)
    return dict(ser.validated_data)


class TreeView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        t = learning().tree(actor_of(request))
        return Response({
            "folders": [s.folder(f, t.counts.get(f.id, (0, 0)), can_edit=f.id in t.editable) for f in t.folders],
            "exercises": [s.progress(p) for p in t.exercises],
        })


class FolderListView(APIView):
    @extend_schema(request=s.FolderIn, responses={201: dict})
    def post(self, request: Request) -> Response:
        data = valid(s.FolderIn, request)
        f = learning().create_folder(actor_of(request), data["name"], data.get("parent_id"))
        audit(request, "folder.create", target_type="folder", target_id=f.id, detail=f.name)
        return Response(s.folder(f, can_edit=True), status=status.HTTP_201_CREATED)


class FolderDetailView(APIView):
    @extend_schema(request=s.FolderUpdateIn, responses={200: dict})
    def patch(self, request: Request, folder_id: UUID) -> Response:
        data = valid(s.FolderUpdateIn, request)
        f = learning().update_folder(actor_of(request), folder_id, name=data.get("name"),
                                     parent_id=data.get("parent_id", UNSET),
                                     position=data.get("position"))
        return Response(s.folder(f, can_edit=True))

    @extend_schema(responses={200: dict})
    def delete(self, request: Request, folder_id: UUID) -> Response:
        moved = learning().delete_folder(actor_of(request), folder_id)
        audit(request, "folder.delete", target_type="folder", target_id=folder_id)
        return Response({"exercises_moved": moved})


class PlacementView(APIView):
    @extend_schema(request=s.PlacementIn, responses={204: None})
    def put(self, request: Request, exercise_id: UUID) -> Response:
        learning().place_exercise(actor_of(request), exercise_id, valid(s.PlacementIn, request)["folder_id"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyProgressView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        summary, items = learning().my_progress(actor_of(request))
        return Response({"summary": s.summary(summary), "exercises": [s.progress(i) for i in items]})


class LeaderboardView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        a = actor_of(request)
        rows, me = learning().leaderboard(a)
        return Response({"rows": [s.leader(r, a.id) for r in rows], "me": s.leader(me, a.id) if me else None})


class StudentsView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        rows = learning().students(actor_of(request))
        return Response([{**s.person(r.person), **s.summary(r.summary), "last_submission_at": r.last_submission_at}
                         for r in rows])


class StudentDetailView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request, student_id: UUID) -> Response:
        p, items = learning().student_detail(actor_of(request), student_id)
        return Response({"student": s.person(p), "summary": s.summary(summarize(items)),
                         "exercises": [s.progress(i) for i in items]})


class TeachersView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response([s.teacher(t) for t in learning().teachers(actor_of(request))])
