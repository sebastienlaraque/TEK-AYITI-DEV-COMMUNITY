"""Journal d'audit et réglages de la plateforme (shared kernel, utilisés par tous les contextes)."""

from typing import Any
from uuid import UUID

from django.contrib.auth import get_user_model

from .models import AuditLog, Setting

REGISTRATION_APPROVAL = "require_registration_approval"


def record(actor_id: UUID | None, action: str, *, target_type: str = "", target_id: Any = "", detail: str = "") -> None:
    # Seul l'identifiant de l'auteur est conservé, jamais son e-mail : l'adresse est retrouvée à la lecture
    # (actor_labels), si bien qu'un compte supprimé (adresse anonymisée) ne laisse aucune adresse dans le journal.
    AuditLog.objects.create(actor_id=actor_id, action=action[:60], target_type=target_type[:40],
                            target_id=str(target_id or "")[:64], detail=detail.replace("\n", " ")[:500])


def actor_labels(actor_ids: set[UUID]) -> dict[UUID, str]:
    """E-mail ACTUEL des auteurs ; « Compte supprimé » pour un compte supprimé."""
    rows = get_user_model().objects.filter(pk__in=actor_ids).values_list("id", "email", "deleted_at")
    return {i: ("Compte supprimé" if deleted else email) for i, email, deleted in rows}


def get_bool(key: str, default: bool = False) -> bool:
    value = Setting.objects.filter(pk=key).values_list("value", flat=True).first()
    return default if value is None else value == "true"


def set_bool(key: str, value: bool) -> None:
    Setting.objects.update_or_create(key=key, defaults={"value": "true" if value else "false"})


def registration_requires_approval() -> bool:
    # Fermé par défaut : sans validation, n'importe qui sur Internet pourrait créer un compte et faire exécuter
    # du code par le serveur (soumissions). Un administrateur peut rouvrir l'inscription libre dans les réglages.
    return get_bool(REGISTRATION_APPROVAL, default=True)
