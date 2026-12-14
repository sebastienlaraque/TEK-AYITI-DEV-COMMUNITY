from typing import Any

from rest_framework import serializers

from ..domain.model import User


def user_to_dict(user: User) -> dict[str, Any]:
    return {
        "id": str(user.id), "email": user.email.value, "full_name": user.full_name, "role": user.role.value,
        "status": user.status.value, "bio": user.bio, "preferred_language": user.preferred_language,
        "group_name": user.group_name, "avatar_version": user.avatar_version,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


class UserOut(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    email = serializers.EmailField()
    full_name = serializers.CharField()
    role = serializers.CharField()
    status = serializers.CharField()
    bio = serializers.CharField()
    preferred_language = serializers.CharField()
    group_name = serializers.CharField()
    avatar_version = serializers.IntegerField()
    created_at = serializers.DateTimeField(allow_null=True)


class RegisterIn(serializers.Serializer[Any]):
    email = serializers.CharField(max_length=254)
    full_name = serializers.CharField(max_length=120)
    password = serializers.CharField(max_length=200, trim_whitespace=False)


class LoginIn(serializers.Serializer[Any]):
    email = serializers.CharField(max_length=254)
    password = serializers.CharField(max_length=200, trim_whitespace=False)


class ProfileIn(serializers.Serializer[Any]):
    full_name = serializers.CharField(max_length=120, required=False)
    bio = serializers.CharField(max_length=500, required=False, allow_blank=True)
    preferred_language = serializers.ChoiceField(choices=["fr", "en", "ht"], required=False)
    group_name = serializers.CharField(max_length=100, required=False, allow_blank=True)


class AvatarIn(serializers.Serializer[Any]):
    image = serializers.CharField(max_length=3_000_000)  # data URL base64 (2 Mo d'image maximum)


class ChangePasswordIn(serializers.Serializer[Any]):
    current_password = serializers.CharField(max_length=200, trim_whitespace=False)
    new_password = serializers.CharField(max_length=200, trim_whitespace=False)


class ResetRequestIn(serializers.Serializer[Any]):
    email = serializers.CharField(max_length=254)


class ResetConfirmIn(serializers.Serializer[Any]):
    email = serializers.CharField(max_length=254)
    code = serializers.CharField(max_length=20)
    new_password = serializers.CharField(max_length=200, trim_whitespace=False)


class VerifyEmailIn(serializers.Serializer[Any]):
    email = serializers.CharField(max_length=254)
    code = serializers.CharField(max_length=20)


class RegisterOut(serializers.Serializer[Any]):
    email = serializers.EmailField()
    verification_required = serializers.BooleanField()
    code_sent = serializers.BooleanField()


class RoleIn(serializers.Serializer[Any]):
    role = serializers.CharField(max_length=16)


class StatusIn(serializers.Serializer[Any]):
    status = serializers.CharField(max_length=16)
