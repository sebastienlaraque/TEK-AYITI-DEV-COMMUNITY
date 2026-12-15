"""Notifications : envoi depuis les vues (après l'action réussie) et API de la cloche."""

import logging
from collections.abc import Iterable
from typing import Any
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.infrastructure import notifications as _notifications

from .authentication import current_user_id

log = logging.getLogger("tek.notifications")


def notify(user_ids: Iterable[UUID] | UUID, kind: str, title: str, *, body: str = "", link: str = "",
           request: Request | None = None) -> None:
    """Prévient des utilisateurs. Jamais l'auteur de l'action ; une erreur ici n'annule jamais l'action."""
    ids = [user_ids] if isinstance(user_ids, UUID) else list(user_ids)
    exclude = getattr(getattr(request, "user", None), "pk", None) if request is not None else None
    try:
        _notifications.create(ids, kind, title, body=body, link=link, exclude=exclude)
    except Exception:
        log.exception("Notification « %s » non enregistrée", kind)


def notify_role(role: str, kind: str, title: str, *, body: str = "", link: str = "", request: Request | None = None) -> None:
    try:
        ids = _notifications.active_ids(role)
    except Exception:
        log.exception("Destinataires introuvables pour « %s »", kind)
        return
    notify(ids, kind, title, body=body, link=link, request=request)


class _ReadIn(serializers.Serializer[Any]):
    ids = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, max_length=200)


class NotificationsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(_notifications.latest(current_user_id(request)))


class NotificationsReadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=_ReadIn, responses={204: None})
    def post(self, request: Request) -> Response:
        data = _ReadIn(data=request.data)
        data.is_valid(raise_exception=True)
        _notifications.mark_read(current_user_id(request), data.validated_data.get("ids"))
        return Response(status=status.HTTP_204_NO_CONTENT)
