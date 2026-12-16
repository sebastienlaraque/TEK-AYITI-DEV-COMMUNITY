"""Vues minces Live coding (REST). Le temps réel passe par le WebSocket (consumers.py)."""

from uuid import UUID

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.interface.actor import actor_of
from shared.interface.audit import audit
from shared.interface.validation import valid

from ..application.use_cases import Who, snapshot, summary
from ..infrastructure import container
from .consumers import group_name


def who(request: Request) -> Who:
    return Who(actor_of(request), str(getattr(request.user, "full_name", "") or ""))


class RoomIn(serializers.Serializer):  # type: ignore[type-arg]
    title = serializers.CharField(max_length=120)


class RoomListView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response([summary(r) for r in container.live().list_open()])

    @extend_schema(request=RoomIn, responses={201: dict})
    def post(self, request: Request) -> Response:
        room = container.live().start(who(request), valid(RoomIn, request)["title"])
        audit(request, "live.start", target_type="live_room", target_id=room.id, detail=room.title)
        return Response(snapshot(room), status=status.HTTP_201_CREATED)


class RoomDetailView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request, room_id: UUID) -> Response:
        return Response(snapshot(container.live().get(room_id)))

    @extend_schema(responses={204: None})
    def delete(self, request: Request, room_id: UUID) -> Response:
        container.live().close(who(request), room_id)
        audit(request, "live.close", target_type="live_room", target_id=room_id)
        layer = get_channel_layer()
        if layer is not None:
            async_to_sync(layer.group_send)(group_name(room_id), {"type": "room.closed"})
        return Response(status=status.HTTP_204_NO_CONTENT)
