"""Garde-fous d'autorisation communs aux use cases."""

from typing import Protocol

from shared.domain.errors import PermissionDenied


class HasStaffRole(Protocol):
    @property
    def is_staff(self) -> bool: ...


def require_staff(actor: HasStaffRole) -> None:
    """Réservé aux mentors et administrateurs."""
    if not actor.is_staff:
        raise PermissionDenied()
