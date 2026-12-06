from dataclasses import dataclass
from typing import Literal, cast

from django.conf import settings
from django.http import HttpRequest
from rest_framework.response import Response

SameSite = Literal["Lax", "Strict", "None"]


@dataclass(frozen=True)
class AuthCookieConfig:
    access: str
    refresh: str
    secure: bool
    samesite: SameSite
    refresh_path: str
    access_max_age: int
    refresh_max_age: int


def auth_cookie_config() -> AuthCookieConfig:
    cfg = settings.AUTH_COOKIES
    jwt = settings.SIMPLE_JWT
    return AuthCookieConfig(
        access=str(cfg["ACCESS"]), refresh=str(cfg["REFRESH"]), secure=bool(cfg["SECURE"]),
        samesite=cast(SameSite, cfg["SAMESITE"]), refresh_path=str(cfg["REFRESH_PATH"]),
        access_max_age=int(jwt["ACCESS_TOKEN_LIFETIME"].total_seconds()),
        refresh_max_age=int(jwt["REFRESH_TOKEN_LIFETIME"].total_seconds()),
    )


def read_access_cookie(request: HttpRequest) -> str | None:
    return request.COOKIES.get(auth_cookie_config().access)


def read_refresh_cookie(request: HttpRequest) -> str | None:
    return request.COOKIES.get(auth_cookie_config().refresh)


def set_auth_cookies(response: Response, access: str, refresh: str | None = None) -> None:
    c = auth_cookie_config()
    response.set_cookie(c.access, access, max_age=c.access_max_age, httponly=True, secure=c.secure,
                        samesite=c.samesite, path="/")
    if refresh is not None:
        response.set_cookie(c.refresh, refresh, max_age=c.refresh_max_age, httponly=True, secure=c.secure,
                            samesite=c.samesite, path=c.refresh_path)


def clear_auth_cookies(response: Response) -> None:
    c = auth_cookie_config()
    response.delete_cookie(c.access, path="/", samesite=c.samesite)
    response.delete_cookie(c.refresh, path=c.refresh_path, samesite=c.samesite)
