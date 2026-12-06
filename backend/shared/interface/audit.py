from typing import Any

from rest_framework.request import Request

from shared.infrastructure import audit as _audit

from .authentication import current_user_id


def audit(request: Request, action: str, *, target_type: str = "", target_id: Any = "", detail: str = "") -> None:
    """Trace une action d'un professeur ou d'un administrateur dans le journal d'audit."""
    _audit.record(current_user_id(request), action, target_type=target_type, target_id=target_id, detail=detail)
