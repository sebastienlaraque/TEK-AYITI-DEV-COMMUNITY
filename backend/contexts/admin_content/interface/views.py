"""Vues minces Admin Content."""

from typing import Any
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.domain.errors import ValidationError as DomainValidationError
from shared.interface.actor import actor_of
from shared.interface.audit import audit
from shared.interface.permissions import IsAdmin, IsMentorOrAdmin

from ..application.use_cases import ImportRequest
from ..domain import importer
from ..domain.model import Report
from ..infrastructure import container


class ReportIn(serializers.Serializer):  # type: ignore[type-arg]
    target_type = serializers.CharField(max_length=20)
    target_id = serializers.UUIDField()
    reason = serializers.CharField(max_length=1000)


class ResolveIn(serializers.Serializer):  # type: ignore[type-arg]
    decision = serializers.CharField(max_length=20)
    note = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class SettingsIn(serializers.Serializer):  # type: ignore[type-arg]
    require_registration_approval = serializers.BooleanField()


class FileIn(serializers.Serializer):  # type: ignore[type-arg]
    path = serializers.CharField(max_length=500)
    content = serializers.CharField(max_length=400_000, allow_blank=True, trim_whitespace=False)


class ImportIn(serializers.Serializer):  # type: ignore[type-arg]
    files = FileIn(many=True, required=False, default=list)
    zip_base64 = serializers.CharField(required=False, allow_null=True, allow_blank=True, max_length=12_000_000)


class ApplyIn(ImportIn):
    overrides = serializers.DictField(child=serializers.DictField(), required=False, default=dict)
    parent_folder_id = serializers.UUIDField(required=False, allow_null=True)
    publish = serializers.BooleanField(required=False, default=False)


class GenerateIn(serializers.Serializer):  # type: ignore[type-arg]
    content = serializers.CharField(max_length=400_000, trim_whitespace=False)
    path = serializers.CharField(max_length=300, required=False, default="test_exercice.py")
    hidden = serializers.BooleanField(required=False, default=False)


def valid(cls: type[Any], request: Request) -> dict[str, Any]:
    ser = cls(data=request.data)
    ser.is_valid(raise_exception=True)
    return dict(ser.validated_data)


def _report(r: Report, preview: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"id": str(r.id), "target_type": r.target_type.value, "target_id": str(r.target_id), "reason": r.reason,
            "status": r.status.value, "created_at": r.created_at, "resolved_at": r.resolved_at, "note": r.note,
            "content": preview}


class ReportCreateView(APIView):
    @extend_schema(request=ReportIn, responses={201: dict})
    def post(self, request: Request) -> Response:
        d = valid(ReportIn, request)
        container.moderation().report(actor_of(request), d["target_type"], d["target_id"], d["reason"])
        return Response({"ok": True}, status=status.HTTP_201_CREATED)


class ReportQueueView(APIView):
    permission_classes = [IsMentorOrAdmin]

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        rows = container.moderation().queue(actor_of(request), request.query_params.get("status") or "open")
        return Response([_report(r, p) for r, p in rows])


class ReportResolveView(APIView):
    permission_classes = [IsMentorOrAdmin]

    @extend_schema(request=ResolveIn, responses={200: dict})
    def post(self, request: Request, report_id: UUID) -> Response:
        d = valid(ResolveIn, request)
        return Response(_report(container.moderation().resolve(actor_of(request), report_id, d["decision"], d["note"])))


class DashboardView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        d = container.platform().dashboard(actor_of(request))
        return Response({**d.__dict__, "daily_submissions": [{"day": day, "count": n} for day, n in d.daily_submissions]})


class AuditView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        q = request.query_params
        try:
            offset, limit = int(q.get("offset", 0)), int(q.get("limit", 50))
        except ValueError:
            offset, limit = 0, 50
        rows, total = container.platform().audit(actor_of(request), action=q.get("action"), offset=offset, limit=limit)
        return Response({"count": total, "results": [r.__dict__ for r in rows]})


class SettingsView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(container.platform().get_settings(actor_of(request)))

    @extend_schema(request=SettingsIn, responses={200: dict})
    def put(self, request: Request) -> Response:
        d = valid(SettingsIn, request)
        return Response(container.platform().update_settings(actor_of(request), d["require_registration_approval"]))


class ImportPreviewView(APIView):
    permission_classes = [IsMentorOrAdmin]

    @extend_schema(request=ImportIn, responses={200: dict})
    def post(self, request: Request) -> Response:
        d = valid(ImportIn, request)
        return Response(container.importing().preview(actor_of(request), ImportRequest(d["files"], d.get("zip_base64"))))


class ImportApplyView(APIView):
    permission_classes = [IsMentorOrAdmin]

    @extend_schema(request=ApplyIn, responses={201: dict})
    def post(self, request: Request) -> Response:
        d = valid(ApplyIn, request)
        created = container.importing().apply(actor_of(request), ImportRequest(d["files"], d.get("zip_base64")),
                                              d["overrides"], d.get("parent_folder_id"), d["publish"])
        return Response({"created": created}, status=status.HTTP_201_CREATED)


class MetadataIn(ImportIn):
    solution_code = serializers.CharField(required=False, allow_blank=True, default="", max_length=200_000,
                                          trim_whitespace=False)
    force = serializers.BooleanField(required=False, default=False)
    use_ai = serializers.BooleanField(required=False, default=True)
    exercise_path = serializers.CharField(required=False, allow_blank=True, default="", max_length=500)


def _only_exercise(files: dict[str, str], path: str) -> dict[str, str]:
    """Fichiers du seul exercice demandé (dossier de l'exercice, sous-dossiers compris) : rien d'autre n'est analysé."""
    path = path.strip().strip("/")
    if not path or path == ".":
        return {p: c for p, c in files.items() if "/" not in p}
    return {p: c for p, c in files.items() if p == path or p.startswith(path + "/")}


class MetadataView(APIView):
    """Propose les métadonnées d'UN exercice ; appel explicite uniquement (jamais à la consultation), mis en cache."""

    permission_classes = [IsMentorOrAdmin]

    @extend_schema(request=MetadataIn, responses={200: dict})
    def post(self, request: Request) -> Response:
        d = valid(MetadataIn, request)
        try:
            files = importer.collect(d["files"], d.get("zip_base64"))
        except importer.ImportErrorUser as e:
            raise DomainValidationError(str(e)) from e
        if d["exercise_path"]:
            files = _only_exercise(files, d["exercise_path"])
        result = container.exercise_metadata().generate(actor_of(request), files, solution_code=d["solution_code"],
                                                         force=d["force"], use_ai=d["use_ai"])
        if result["source"] == "ai":
            audit(request, "exercise.metadata_ai", detail=result["fingerprint"][:12])
        return Response(result)


class GenerateView(APIView):
    permission_classes = [IsMentorOrAdmin]

    @extend_schema(request=GenerateIn, responses={200: dict})
    def post(self, request: Request) -> Response:
        d = valid(GenerateIn, request)
        return Response(container.importing().generate(actor_of(request), d["content"], d["path"], d["hidden"]))
