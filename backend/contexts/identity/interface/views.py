"""Vues minces : validation de forme → use case → réponse."""

from typing import Any
from uuid import UUID

from django.http import HttpResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.infrastructure.client_ip import client_ip
from shared.interface.audit import audit
from shared.interface.authentication import current_user_id, enforce_csrf
from shared.interface.cookies import clear_auth_cookies, read_access_cookie, read_refresh_cookie, set_auth_cookies
from shared.interface.notify import notify
from shared.interface.permissions import IsAdmin
from shared.interface.revocation import revoke_access_token
from shared.interface.throttles import ApiUserThrottle, PasswordChangeThrottle, SignupThrottle

from ..application.use_cases import LoginCommand, RegisterCommand, UpdateProfileCommand
from ..infrastructure import avatar, container, tokens
from ..infrastructure.public_profile import public_profile
from . import serializers as s

_ROLE_LABELS = {"student": "étudiant", "mentor": "professeur", "admin": "administrateur"}


def _client_ip(request: Request) -> str:
    return client_ip(request.META)


def _valid(serializer_cls: type[Any], request: Request) -> dict[str, Any]:
    ser = serializer_cls(data=request.data)
    ser.is_valid(raise_exception=True)
    return dict(ser.validated_data)


class PublicView(APIView):
    """Routes accessibles sans session, mais protégées par CSRF (connexion, inscription…)."""

    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]

    def initial(self, request: Request, *args: Any, **kwargs: Any) -> None:
        super().initial(request, *args, **kwargs)
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            enforce_csrf(request)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(PublicView):
    @extend_schema(responses={204: None})
    def get(self, request: Request) -> Response:
        return Response(status=status.HTTP_204_NO_CONTENT)


class RegisterView(PublicView):
    throttle_classes = [SignupThrottle]

    @extend_schema(request=s.RegisterIn, responses={201: s.UserOut})
    def post(self, request: Request) -> Response:
        """Crée le compte (sans code par e-mail) et ouvre la session, sauf si l'inscription attend une approbation."""
        result = container.register().execute(RegisterCommand(**_valid(s.RegisterIn, request)))
        body = s.user_to_dict(result.user)
        if not result.user.is_active:  # inscriptions soumises à approbation : pas de session avant validation
            return Response({**body, "pending": True}, status=status.HTTP_201_CREATED)
        response = Response(body, status=status.HTTP_201_CREATED)
        set_auth_cookies(response, *tokens.issue_tokens(result.user.id))
        return response


class LoginView(PublicView):
    @extend_schema(request=s.LoginIn, responses={200: s.UserOut})
    def post(self, request: Request) -> Response:
        data = _valid(s.LoginIn, request)
        user = container.authenticate().execute(LoginCommand(ip=_client_ip(request), **data))
        response = Response(s.user_to_dict(user))
        set_auth_cookies(response, *tokens.issue_tokens(user.id))
        return response


class RefreshView(PublicView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request: Request) -> Response:
        access, refresh = tokens.rotate(read_refresh_cookie(request))
        response = Response(status=status.HTTP_204_NO_CONTENT)
        set_auth_cookies(response, access, refresh)
        return response


class LogoutView(PublicView):
    @extend_schema(request=None, responses={204: None})
    def post(self, request: Request) -> Response:
        tokens.blacklist(read_refresh_cookie(request))
        revoke_access_token(read_access_cookie(request))  # audit P9 : plus 15 min de session après la déconnexion
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_auth_cookies(response)
        return response


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: s.UserOut})
    def get(self, request: Request) -> Response:
        return Response(s.user_to_dict(container.get_user().execute(current_user_id(request))))

    @extend_schema(request=s.ProfileIn, responses={200: s.UserOut})
    def patch(self, request: Request) -> Response:
        ser = s.ProfileIn(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        user = container.update_profile().execute(UpdateProfileCommand(user_id=current_user_id(request), **ser.validated_data))
        return Response(s.user_to_dict(user))


class ChangePasswordView(APIView):
    throttle_classes = [PasswordChangeThrottle, ApiUserThrottle]

    @extend_schema(request=s.ChangePasswordIn, responses={204: None})
    def post(self, request: Request) -> Response:
        data = _valid(s.ChangePasswordIn, request)
        container.change_password().execute(current_user_id(request), data["current_password"], data["new_password"])
        response = Response(status=status.HTTP_204_NO_CONTENT)
        set_auth_cookies(response, *tokens.issue_tokens(current_user_id(request)))  # nouvelle session, les autres sont révoquées
        return response


class UserListView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses={200: s.UserOut(many=True)})
    def get(self, request: Request) -> Response:
        q = request.query_params
        offset = int(q.get("offset", 0)) if q.get("offset", "0").isdigit() else 0
        limit = int(q.get("limit", 20)) if q.get("limit", "20").isdigit() else 20
        users, total = container.list_users().execute(
            current_user_id(request), role=q.get("role") or None, search=q.get("search") or None, offset=offset, limit=limit)
        return Response({"count": total, "results": [s.user_to_dict(u) for u in users]})


class UserRoleView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(request=s.RoleIn, responses={200: s.UserOut})
    def post(self, request: Request, user_id: UUID) -> Response:
        user = container.change_role().execute(current_user_id(request), user_id, _valid(s.RoleIn, request)["role"])
        audit(request, "user.role", target_type="user", target_id=user.id, detail=f"-> {user.role.value}")
        notify(user.id, "user.role", f"Votre rôle est maintenant : {_ROLE_LABELS[user.role.value]}",
               body="Reconnectez-vous si certaines pages n'apparaissent pas encore.", link="/tableau-de-bord", request=request)
        return Response(s.user_to_dict(user))


class UserPasswordResetView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(request=None, responses={200: None})
    def post(self, request: Request, user_id: UUID) -> Response:
        user, password = container.admin_reset_password().execute(current_user_id(request), user_id)
        audit(request, "user.password_reset", target_type="user", target_id=user.id)
        notify(user.id, "user.password_reset", "Votre mot de passe a été réinitialisé par un administrateur",
               body="Si vous n'êtes pas à l'origine de la demande, prévenez un administrateur.", link="/profil",
               request=request)
        return Response({"temporary_password": password})  # affiché une seule fois ; jamais journalisé


class UserStatusView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(request=s.StatusIn, responses={200: s.UserOut})
    def post(self, request: Request, user_id: UUID) -> Response:
        user = container.change_status().execute(current_user_id(request), user_id, _valid(s.StatusIn, request)["status"])
        audit(request, "user.status", target_type="user", target_id=user.id,
              detail=f"-> {user.status.value}")
        if user.is_active:
            notify(user.id, "user.active", "Votre compte est actif", body="Bienvenue sur TEK-AYITI DevCommunity !",
                   link="/tableau-de-bord", request=request)
        return Response(s.user_to_dict(user))


class UserDetailView(APIView):
    permission_classes = [IsAdmin]

    @extend_schema(responses={204: None})
    def delete(self, request: Request, user_id: UUID) -> Response:
        container.delete_user().execute(current_user_id(request), user_id)
        audit(request, "user.delete", target_type="user", target_id=user_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyAvatarView(APIView):
    @extend_schema(request=s.AvatarIn, responses={200: dict})
    def put(self, request: Request) -> Response:
        version = avatar.save(current_user_id(request), _valid(s.AvatarIn, request)["image"])
        return Response({"avatar_version": version})

    @extend_schema(responses={204: None})
    def delete(self, request: Request) -> Response:
        avatar.remove(current_user_id(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class AvatarImageView(APIView):
    @extend_schema(responses={200: bytes})
    def get(self, request: Request, user_id: UUID) -> HttpResponse:
        found = avatar.load(user_id)
        if found is None:
            return HttpResponse(status=404)
        response = HttpResponse(found[0], content_type=found[1])
        response["Cache-Control"] = "private, max-age=86400"  # l'URL change avec ?v=avatar_version
        response["Content-Security-Policy"] = "default-src 'none'"
        return response


class PublicProfileView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request, user_id: UUID) -> Response:
        return Response(public_profile(user_id))
