"""Vues minces Exercises."""

from typing import Any
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.domain.errors import ValidationError
from shared.interface.audit import audit
from shared.interface.authentication import current_user_id
from shared.interface.notify import notify, notify_role
from shared.interface.throttles import ApiUserThrottle, SubmitThrottle

from ..domain.model import Actor
from ..infrastructure import container
from ..infrastructure.repositories import student_names
from . import serializers as s


def actor(request: Request) -> Actor:
    return Actor(id=current_user_id(request), role=str(getattr(request.user, "role", "")))


def valid(cls: type[Any], request: Request, *, partial: bool = False) -> dict[str, Any]:
    ser = cls(data=request.data, partial=partial)
    ser.is_valid(raise_exception=True)
    return dict(ser.validated_data)


# ------------------------------------------------------------------ gestion
class ManageListView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        items = container.manage().list(actor(request), mine=request.query_params.get("mine") == "1",
                                        search=request.query_params.get("search") or None)
        a = actor(request)
        return Response([s.exercise_manage(e, can_edit=e.can_be_managed_by(a)) for e in items])

    @extend_schema(request=s.ExerciseIn, responses={201: dict})
    def post(self, request: Request) -> Response:
        ex = container.manage().create(actor(request), valid(s.ExerciseIn, request))
        audit(request, "exercise.create", target_type="exercise", target_id=ex.id, detail=ex.title)
        return Response(s.exercise_manage(ex), status=status.HTTP_201_CREATED)

    @extend_schema(responses={204: None})
    def delete(self, request: Request) -> Response:
        container.manage().delete_all(actor(request))
        audit(request, "exercise.delete_all", target_type="exercise")
        return Response(status=status.HTTP_204_NO_CONTENT)


class ManageDetailView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request, exercise_id: UUID) -> Response:
        ex, tests, can_edit = container.manage().get(actor(request), exercise_id)
        return Response({**s.exercise_manage(ex, can_edit=can_edit),
                         "tests": [s.test_file(t, with_content=can_edit) for t in tests]})

    @extend_schema(request=s.ExerciseUpdateIn, responses={200: dict})
    def patch(self, request: Request, exercise_id: UUID) -> Response:
        data = valid(s.ExerciseUpdateIn, request, partial=True)
        version = data.pop("version", None)
        if not isinstance(version, int):
            raise ValidationError("Version manquante.", details={"version": ["required"]})
        return Response(s.exercise_manage(container.manage().update(actor(request), exercise_id, version, data)))

    @extend_schema(responses={204: None})
    def delete(self, request: Request, exercise_id: UUID) -> Response:
        container.manage().delete(actor(request), exercise_id)
        audit(request, "exercise.delete", target_type="exercise", target_id=exercise_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ManageStatusView(APIView):
    @extend_schema(request=s.StatusIn, responses={200: dict})
    def post(self, request: Request, exercise_id: UUID) -> Response:
        ex = container.manage().change_status(actor(request), exercise_id, valid(s.StatusIn, request)["status"])
        audit(request, f"exercise.{ex.status.value}", target_type="exercise", target_id=ex.id, detail=ex.title)
        if ex.status.value == "published":
            notify_role("student", "exercise.published", f"Nouvel exercice : {ex.title}", body=ex.short_description,
                        link=f"/exercices/{ex.id}", request=request)
        return Response(s.exercise_manage(ex))


class ManageActiveView(APIView):
    @extend_schema(request=s.ActiveIn, responses={200: dict})
    def post(self, request: Request, exercise_id: UUID) -> Response:
        ex = container.manage().set_active(actor(request), exercise_id, valid(s.ActiveIn, request)["is_active"])
        return Response(s.exercise_manage(ex))


class TestFileListView(APIView):
    @extend_schema(request=s.TestFileIn, responses={201: dict})
    def post(self, request: Request, exercise_id: UUID) -> Response:
        test = container.manage().add_test(actor(request), exercise_id, valid(s.TestFileIn, request))
        return Response(s.test_file(test), status=status.HTTP_201_CREATED)


class TestFileDetailView(APIView):
    @extend_schema(request=s.TestFileIn, responses={200: dict})
    def patch(self, request: Request, test_id: UUID) -> Response:
        test = container.manage().update_test(actor(request), test_id, valid(s.TestFileIn, request, partial=True))
        return Response(s.test_file(test))

    @extend_schema(responses={204: None})
    def delete(self, request: Request, test_id: UUID) -> Response:
        container.manage().delete_test(actor(request), test_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class VerifySolutionView(APIView):
    @extend_schema(request=None, responses={200: dict})
    def post(self, request: Request, exercise_id: UUID) -> Response:
        return Response(container.manage().verify_solution(actor(request), exercise_id))


class ExerciseSubmissionsView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request, exercise_id: UUID) -> Response:
        subs = container.submissions().for_exercise(actor(request), exercise_id)
        names = student_names({x.student_id for x in subs})
        return Response([{**s.submission_summary(x), "student_name": names.get(x.student_id, ("", ""))[0],
                          "student_email": names.get(x.student_id, ("", ""))[1]} for x in subs])


class LiveView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request, exercise_id: UUID) -> Response:
        ex, workspaces, best = container.submissions().live(actor(request), exercise_id)
        names = student_names({w.student_id for w in workspaces} | set(best))
        rows = []
        for w in workspaces:
            score, attempts = best.get(w.student_id, (None, 0))
            rows.append({
                "student_id": str(w.student_id), "student_name": names.get(w.student_id, ("", ""))[0],
                "student_email": names.get(w.student_id, ("", ""))[1], "code": w.code, "edited_at": w.edited_at,
                "started_at": w.started_at, "time_spent_seconds": w.time_spent_seconds, "locked": w.locked,
                "runs_count": w.runs_count, "last_run_at": w.last_run_at, "last_run_passed": w.last_run_passed,
                "last_run_total": w.last_run_total, "last_run_status": w.last_run_status,
                "best_score": score, "attempts": attempts, "attempts_allowed": w.attempts_allowed(ex),
            })
        rows.sort(key=lambda r: str(r["edited_at"] or r["started_at"] or ""), reverse=True)  # activité récente d'abord
        return Response({"exercise": {"id": str(ex.id), "title": ex.title, "starter_code": ex.starter_code},
                         "students": rows})


class ReopenView(APIView):
    @extend_schema(request=None, responses={200: dict})
    def post(self, request: Request, exercise_id: UUID, student_id: UUID) -> Response:
        ws = container.submissions().reopen(actor(request), exercise_id, student_id)
        notify(student_id, "exercise.reopened", "Une nouvelle tentative vous a été accordée",
               body="Votre professeur a rouvert l'exercice : vous pouvez soumettre à nouveau.",
               link=f"/exercices/{exercise_id}", request=request)
        return Response({**s.workspace_state(ws), "extra_attempts": ws.extra_attempts})


# ------------------------------------------------------------------ étudiant
class CatalogView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        items = container.student().catalog(actor(request), search=request.query_params.get("search") or None)
        return Response([s.catalog_item(i) for i in items])


class WorkspaceView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request, exercise_id: UUID) -> Response:
        return Response(s.workspace_view(container.student().open(actor(request), exercise_id)))


class DraftView(APIView):
    @extend_schema(request=s.CodeIn, responses={200: dict})
    def put(self, request: Request, exercise_id: UUID) -> Response:
        ws = container.student().save_draft(actor(request), exercise_id, valid(s.CodeIn, request)["code"])
        return Response(s.workspace_state(ws))


class TimeView(APIView):
    @extend_schema(request=s.TimeIn, responses={200: dict})
    def post(self, request: Request, exercise_id: UUID) -> Response:
        ws = container.student().track_time(actor(request), exercise_id, valid(s.TimeIn, request)["seconds"])
        return Response(s.workspace_state(ws))


class RunView(APIView):
    @extend_schema(request=s.RunIn, responses={200: dict})
    def post(self, request: Request, exercise_id: UUID) -> Response:
        d = valid(s.RunIn, request)
        ws = container.student().record_run(actor(request), exercise_id, d["passed"], d["total"], d["status"])
        return Response({"runs_count": ws.runs_count, "verification": "client_reported"})


class SubmitView(APIView):
    throttle_classes = [SubmitThrottle, ApiUserThrottle]

    @extend_schema(request=s.SubmitIn, responses={201: dict})
    def post(self, request: Request, exercise_id: UUID) -> Response:
        d = valid(s.SubmitIn, request)
        sub, view, used, allowed = container.student().submit(actor(request), exercise_id, d["code"], d["final"])
        return Response({"submission": s.submission_summary(sub), "result": view, "attempts_used": used,
                         "attempts_allowed": allowed, "locked": d["final"]}, status=status.HTTP_201_CREATED)


class SubmissionDetailView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request, submission_id: UUID) -> Response:
        sub, result = container.submissions().detail(actor(request), submission_id)
        return Response({**s.submission_summary(sub), "code": sub.code, "result": result})

    @extend_schema(responses={204: None})
    def delete(self, request: Request, submission_id: UUID) -> Response:
        container.submissions().delete(actor(request), submission_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
