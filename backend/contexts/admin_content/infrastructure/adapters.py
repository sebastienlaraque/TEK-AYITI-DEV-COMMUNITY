from datetime import timedelta
from typing import Any
from uuid import UUID

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db.models import Avg, Count
from django.db.models.functions import TruncDate
from django.utils import timezone

from contexts.exercises.domain.model import Actor as ExerciseActor
from contexts.exercises.infrastructure import container as exercises
from contexts.learning.infrastructure import models as learning
from shared.domain.errors import DomainError
from shared.infrastructure import audit as shared_audit
from shared.infrastructure.models import AuditLog

from ..domain.model import Dashboard, Report, ReportStatus, TargetType
from ..domain.ports import AuditEntry
from . import models as m

_MODELS = {TargetType.TOPIC: ("community", "Topic"), TargetType.REPLY: ("community", "Reply"),
           TargetType.PROJECT: ("projects", "Project"), TargetType.FEEDBACK: ("projects", "Feedback")}


def _report(r: m.Report) -> Report:
    return Report(id=r.id, target_type=TargetType(r.target_type), target_id=r.target_id, reporter_id=r.reporter_id,
                  reason=r.reason, created_at=r.created_at, status=ReportStatus(r.status), resolved_by=r.resolved_by_id,
                  resolved_at=r.resolved_at, note=r.note)


class DjangoReportRepository:
    def get(self, report_id: UUID) -> Report | None:
        r = m.Report.objects.filter(pk=report_id).first()
        return _report(r) if r else None

    def add(self, r: Report) -> None:
        m.Report.objects.create(id=r.id, target_type=r.target_type.value, target_id=r.target_id,
                                reporter_id=r.reporter_id, reason=r.reason, created_at=r.created_at)

    def save(self, r: Report) -> None:
        m.Report.objects.filter(pk=r.id).update(status=r.status.value, resolved_by_id=r.resolved_by,
                                                resolved_at=r.resolved_at, note=r.note)

    def list(self, status: ReportStatus | None) -> list[Report]:
        qs = m.Report.objects.all()
        if status is not None:
            qs = qs.filter(status=status.value)
        return [_report(r) for r in qs[:200]]

    def open_for(self, target_type: TargetType, target_id: UUID, reporter_id: UUID) -> bool:
        return m.Report.objects.filter(target_type=target_type.value, target_id=target_id, reporter_id=reporter_id,
                                       status="open").exists()

    def resolve_all_for(self, r: Report) -> None:
        m.Report.objects.filter(target_type=r.target_type.value, target_id=r.target_id, status="open").update(
            status=r.status.value, resolved_by_id=r.resolved_by, resolved_at=r.resolved_at, note=r.note)


class DjangoContentGateway:
    def _row(self, target_type: TargetType, target_id: UUID) -> Any:
        return apps.get_model(*_MODELS[target_type]).objects.filter(pk=target_id).first()

    def preview(self, target_type: TargetType, target_id: UUID) -> dict[str, Any] | None:
        row = self._row(target_type, target_id)
        if row is None:
            return None
        if target_type is TargetType.TOPIC:
            text, link = f"{row.title} — {row.body}", f"/communaute/{row.id}"
        elif target_type is TargetType.REPLY:
            text, link = row.body, f"/communaute/{row.topic_id}"
        elif target_type is TargetType.PROJECT:
            text, link = f"{row.title} — {row.summary}", f"/projets/{row.id}"
        else:
            text, link = row.body, f"/projets/{row.project_id}"
        author: UUID = getattr(row, "author_id", None) or row.owner_id
        name = get_user_model().objects.filter(pk=author).values_list("full_name", flat=True).first() or ""
        return {"excerpt": text[:300], "author": name, "link": link, "hidden": bool(getattr(row, "hidden", False))}

    def hide(self, target_type: TargetType, target_id: UUID) -> None:
        model = apps.get_model(*_MODELS[target_type])
        if target_type is TargetType.FEEDBACK:
            model.objects.filter(pk=target_id).delete()  # un retour n'a pas d'état « masqué » : il est retiré
        else:
            model.objects.filter(pk=target_id).update(hidden=True)


class DjangoPlatformReader:
    def dashboard(self) -> Dashboard:
        users = get_user_model().objects
        exercise = apps.get_model("exercises", "Exercise")
        submission = apps.get_model("exercises", "Submission")
        now = timezone.now()
        week = submission.objects.filter(created_at__gte=now - timedelta(days=7))
        daily = {d.isoformat(): n for d, n in week.annotate(day=TruncDate("created_at")).values_list("day")
                 .annotate(n=Count("id")).values_list("day", "n")}
        days = [(now - timedelta(days=i)).date().isoformat() for i in range(6, -1, -1)]
        avg = week.aggregate(a=Avg("score"))["a"]
        return Dashboard(
            users_by_role=dict(users.values_list("role").annotate(n=Count("id")).values_list("role", "n")),
            users_by_status=dict(users.values_list("status").annotate(n=Count("id")).values_list("status", "n")),
            exercises_by_status=dict(exercise.objects.values_list("status").annotate(n=Count("id"))
                                     .values_list("status", "n")),
            submissions_total=submission.objects.count(), submissions_7d=week.count(),
            average_score_7d=round(float(avg), 1) if avg is not None else None,
            active_today=users.filter(last_activity_at__gte=now - timedelta(hours=24)).count(),
            online_now=users.filter(last_activity_at__gte=now - timedelta(minutes=5)).count(),
            topics=apps.get_model("community", "Topic").objects.count(),
            projects_published=apps.get_model("projects", "Project").objects.filter(status="published").count(),
            open_reports=m.Report.objects.filter(status="open").count(),
            daily_submissions=[(d, daily.get(d, 0)) for d in days],
        )

    def audit(self, *, action: str | None, offset: int, limit: int) -> tuple[list[AuditEntry], int]:
        qs = AuditLog.objects.all()
        if action:
            qs = qs.filter(action__startswith=action)
        page = list(qs[offset:offset + limit])
        labels = shared_audit.actor_labels({a.actor_id for a in page if a.actor_id})
        rows = [AuditEntry(created_at=a.created_at, actor_email=labels.get(a.actor_id, "") if a.actor_id else "",
                           action=a.action, target_type=a.target_type, target_id=a.target_id, detail=a.detail)
                for a in page]
        return rows, qs.count()


class SharedSettings:
    def registration_requires_approval(self) -> bool:
        return shared_audit.registration_requires_approval()

    def set_registration_requires_approval(self, value: bool) -> None:
        shared_audit.set_bool(shared_audit.REGISTRATION_APPROVAL, value)


class SharedAuditTrail:
    def record(self, actor_id: UUID, action: str, *, target_type: str = "", target_id: Any = "", detail: str = "") -> None:
        shared_audit.record(actor_id, action, target_type=target_type, target_id=target_id, detail=detail)


class DjangoExerciseFactory:
    """Passe par les use cases du contexte Exercises : mêmes règles de validation qu'une création manuelle."""

    def ensure_folder(self, actor_id: UUID, name: str, parent_id: UUID | None) -> UUID:
        existing = learning.Folder.objects.filter(parent_id=parent_id, name=name).first()  # un ré-import ne duplique pas
        if existing:
            return existing.id
        folder = learning.Folder.objects.create(name=name, parent_id=parent_id, owner_id=actor_id, created_at=timezone.now())
        return folder.id

    def create(self, actor_id: UUID, role: str, data: dict[str, Any], tests: list[dict[str, Any]],
               folder_id: UUID | None) -> UUID:
        actor = ExerciseActor(id=actor_id, role=role)
        manage = exercises.manage()
        ex = manage.create(actor, data)
        for t in tests:
            manage.add_test(actor, ex.id, {"name": t["name"], "content": t["content"], "visibility": t["visibility"],
                                           "weight": t["weight"]})
        if folder_id is not None:
            learning.ExercisePlacement.objects.update_or_create(exercise_id=ex.id, defaults={"folder_id": folder_id})
        return ex.id

    def verify_and_publish(self, actor_id: UUID, role: str, exercise_id: UUID, has_solution: bool) -> tuple[str, int | None]:
        actor = ExerciseActor(id=actor_id, role=role)
        manage = exercises.manage()
        score: int | None = None
        if has_solution:
            try:
                score = int(manage.verify_solution(actor, exercise_id)["score"])
            except DomainError:
                return "draft", None
            if score != 100:
                return "draft", score
        manage.change_status(actor, exercise_id, "published")
        return "published", score
