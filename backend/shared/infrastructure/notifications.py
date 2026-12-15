"""Notifications (shared kernel, comme le journal d'audit) : création groupée, lecture, purge."""

from collections.abc import Iterable
from datetime import timedelta
from typing import Any
from uuid import UUID

from django.contrib.auth import get_user_model
from django.utils import timezone

from .models import Notification

KEEP_DAYS = 60  # au-delà, une notification déjà lue est supprimée (stockage borné)
PAGE = 30


def create(user_ids: Iterable[UUID], kind: str, title: str, *, body: str = "", link: str = "",
           exclude: UUID | None = None) -> int:
    ids = {u for u in user_ids if u and u != exclude}
    rows = [Notification(user_id=u, kind=kind[:40], title=title[:200], body=body.replace("\n", " ")[:300],
                         link=link[:300]) for u in ids]
    Notification.objects.bulk_create(rows, batch_size=500)
    return len(rows)


def active_ids(role: str) -> list[UUID]:
    return list(get_user_model().objects.filter(role=role, status="active", deleted_at__isnull=True)
                .values_list("id", flat=True))


def latest(user_id: UUID) -> dict[str, Any]:
    """Nombre de non lues + les plus récentes. Purge au passage les notifications lues trop anciennes."""
    Notification.objects.filter(user_id=user_id, read_at__isnull=False,
                                created_at__lt=timezone.now() - timedelta(days=KEEP_DAYS)).delete()
    rows = list(Notification.objects.filter(user_id=user_id)
                .values("id", "kind", "title", "body", "link", "created_at", "read_at")[:PAGE])
    unread = Notification.objects.filter(user_id=user_id, read_at__isnull=True).count()
    return {"unread": unread, "results": [{"id": r["id"], "kind": r["kind"], "title": r["title"], "body": r["body"],
                                           "link": r["link"], "created_at": r["created_at"],
                                           "read": r["read_at"] is not None} for r in rows]}


def mark_read(user_id: UUID, ids: list[int] | None = None) -> int:
    qs = Notification.objects.filter(user_id=user_id, read_at__isnull=True)
    if ids is not None:
        qs = qs.filter(pk__in=ids)
    return qs.update(read_at=timezone.now())
