"""Gestion centralisée des erreurs : format unique {"error": {"code", "message", "details"}}."""

import logging
from typing import Any

from django.db import OperationalError
from rest_framework import exceptions as drf
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

from shared.domain import errors

log = logging.getLogger("tek.api")

_STATUS: dict[type[errors.DomainError], int] = {
    errors.ValidationError: status.HTTP_400_BAD_REQUEST,
    errors.AuthenticationFailed: status.HTTP_401_UNAUTHORIZED,
    errors.PermissionDenied: status.HTTP_403_FORBIDDEN,
    errors.NotFound: status.HTTP_404_NOT_FOUND,
    errors.Conflict: status.HTTP_409_CONFLICT,
    errors.RateLimited: status.HTTP_429_TOO_MANY_REQUESTS,
    errors.ServiceUnavailable: status.HTTP_503_SERVICE_UNAVAILABLE,
}


def _status_for(exc: errors.DomainError) -> int:
    for cls in type(exc).__mro__:
        if cls in _STATUS:
            return _STATUS[cls]
    return status.HTTP_400_BAD_REQUEST


def _body(code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    if isinstance(exc, errors.DomainError):
        return Response(_body(exc.code, exc.message, exc.details), status=_status_for(exc))
    if isinstance(exc, OperationalError):
        # Base injoignable ou pool de connexions plein (attente > DB_POOL_TIMEOUT) : surcharge passagère.
        log.warning("Base de données indisponible : %s", type(exc.__cause__ or exc).__name__)
        return Response(_body("service_unavailable", "Service momentanément surchargé, réessayez dans quelques secondes."),
                        status=status.HTTP_503_SERVICE_UNAVAILABLE, headers={"Retry-After": "5"})
    response = exception_handler(exc, context)
    if response is None:
        log.exception("Erreur non gérée", exc_info=exc)
        return Response(_body("server_error", "Erreur interne du serveur."), status=500)
    if isinstance(exc, drf.ValidationError):
        response.data = _body("validation_error", "Données invalides.", response.data)
    elif isinstance(exc, drf.APIException):
        code = exc.get_codes() if isinstance(exc.get_codes(), str) else exc.default_code
        response.data = _body(str(code), str(exc.detail))
    return response
