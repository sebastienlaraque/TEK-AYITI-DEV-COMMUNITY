"""Validation des corps de requête par un serializer DRF."""

from typing import Any

from rest_framework.request import Request


def valid(cls: type[Any], request: Request, *, partial: bool = False) -> dict[str, Any]:
    """Valide `request.data` avec le serializer `cls` (lève une 400 sinon) et renvoie les données validées."""
    ser = cls(data=request.data, partial=partial)
    ser.is_valid(raise_exception=True)
    return dict(ser.validated_data)
