from typing import Any

from rest_framework.permissions import BasePermission
from rest_framework.request import Request


def has_role(*roles: str) -> type[BasePermission]:
    allowed = frozenset(roles)

    class _HasRole(BasePermission):
        message = "Vous n'avez pas le droit d'effectuer cette action."

        def has_permission(self, request: Request, view: Any) -> bool:
            user = request.user
            return bool(user and getattr(user, "role", None) in allowed)

    _HasRole.__name__ = f"HasRole_{'_'.join(sorted(allowed))}"
    return _HasRole


IsAdmin = has_role("admin")
IsMentorOrAdmin = has_role("mentor", "admin")
