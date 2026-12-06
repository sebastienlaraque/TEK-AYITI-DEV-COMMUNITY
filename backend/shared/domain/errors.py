"""Erreurs métier. Aucune dépendance au framework : l'interface les traduit en HTTP."""

from typing import Any


class DomainError(Exception):
    code = "domain_error"
    default_message = "Opération impossible."

    def __init__(self, message: str | None = None, *, details: dict[str, Any] | None = None) -> None:
        self.message = message or self.default_message
        self.details = details or {}
        super().__init__(self.message)


class ValidationError(DomainError):
    code = "validation_error"
    default_message = "Données invalides."


class NotFound(DomainError):
    code = "not_found"
    default_message = "Ressource introuvable."


class PermissionDenied(DomainError):
    code = "permission_denied"
    default_message = "Vous n'avez pas le droit d'effectuer cette action."


class AuthenticationFailed(DomainError):
    code = "authentication_failed"
    default_message = "Authentification requise."


class Conflict(DomainError):
    code = "conflict"
    default_message = "Conflit avec l'état actuel de la ressource."


class RateLimited(DomainError):
    code = "rate_limited"
    default_message = "Trop de tentatives. Réessayez plus tard."


class ServiceUnavailable(DomainError):
    code = "service_unavailable"
    default_message = "Service momentanément indisponible. Réessayez dans un instant."
