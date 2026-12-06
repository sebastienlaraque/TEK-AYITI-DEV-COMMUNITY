from rest_framework.request import Request

from shared.domain.actor import Actor

from .authentication import current_user_id


def actor_of(request: Request) -> Actor:
    return Actor(id=current_user_id(request), role=str(getattr(request.user, "role", "")))
