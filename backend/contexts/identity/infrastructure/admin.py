"""Admin Django (super administrateurs) : comptes de la plateforme."""

from typing import Any

from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import BaseUserCreationForm, UserChangeForm
from django.http import HttpRequest

from .adapters import JwtSessionRevoker
from .models import LoginFailure, User

admin.site.site_header = "TEK-AYITI DevCommunity — administration"
admin.site.site_title = "TEK-AYITI admin"
admin.site.index_title = "Super administration"


class UserCreateForm(BaseUserCreationForm):  # type: ignore[type-arg]
    class Meta:
        model = User
        fields = ("email", "full_name", "role")


class UserEditForm(UserChangeForm):  # type: ignore[type-arg]
    class Meta:
        model = User
        fields = "__all__"

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        was_admin = self.instance.pk and User.objects.filter(pk=self.instance.pk, role="admin", status="active").exists()
        stays_admin = data.get("role") == "admin" and data.get("status") == "active"
        if was_admin and not stays_admin and User.objects.filter(role="admin", status="active").count() <= 1:
            raise forms.ValidationError("Impossible : c'est le dernier administrateur actif.")
        return data


@admin.register(User)
class UserAdmin(BaseUserAdmin):  # type: ignore[type-arg]
    form = UserEditForm
    add_form = UserCreateForm
    ordering = ("full_name",)
    list_display = ("email", "full_name", "role", "status", "is_superuser", "created_at", "last_login")
    list_filter = ("role", "status", "is_superuser")
    search_fields = ("email", "full_name")
    readonly_fields = ("created_at", "updated_at", "last_login")
    filter_horizontal = ("groups", "user_permissions")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profil", {"fields": ("full_name", "bio", "preferred_language", "group_name")}),
        ("Accès", {"fields": ("role", "status", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login", "created_at", "updated_at")}),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("email", "full_name", "role", "password1", "password2")}),)

    def save_model(self, request: HttpRequest, obj: User, form: Any, change: bool) -> None:
        if obj.role != "admin":
            obj.is_superuser = False
        super().save_model(request, obj, form, change)
        if change and {"role", "status", "is_superuser"} & set(form.changed_data):
            JwtSessionRevoker().revoke_all(obj.pk)  # les nouveaux droits s'appliquent à la prochaine connexion


@admin.register(LoginFailure)
class LoginFailureAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("key", "count", "window_start", "locked_until")
    search_fields = ("key",)
