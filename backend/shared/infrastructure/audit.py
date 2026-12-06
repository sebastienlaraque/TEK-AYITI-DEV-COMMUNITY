"""Journal d'audit et réglages de la plateforme (shared kernel, utilisés par tous les contextes)."""

from typing import Any
from uuid import UUID

from django.contrib.auth import get_user_model

from .models import AuditLog, Setting

REGISTRATION_APPROVAL = "require_registration_approval"


def record(actor_id: UUID | None, action: str, *, target_type: str = "", target_id: Any = "", detail: str = "") -> None:
    email = ""
    if actor_id is not None:
        email = get_user_model().objects.filter(pk=actor_id).values_list("email", flat=True).first() or ""
    AuditLog.objects.create(actor_id=actor_id, actor_email=email, action=action[:60], target_type=target_type[:40],
                            target_id=str(target_id or "")[:64], detail=detail.replace("\n", " ")[:500])


def get_bool(key: str, default: bool = False) -> bool:
    value = Setting.objects.filter(pk=key).values_list("value", flat=True).first()
    return default if value is None else value == "true"


def set_bool(key: str, value: bool) -> None:
    Setting.objects.update_or_create(key=key, defaults={"value": "true" if value else "false"})


def registration_requires_approval() -> bool:
    return get_bool(REGISTRATION_APPROVAL)
