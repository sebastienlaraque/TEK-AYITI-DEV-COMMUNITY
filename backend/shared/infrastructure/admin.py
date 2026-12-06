from django.contrib import admin

from .models import AuditLog, Setting


@admin.register(Setting)
class SettingAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("key", "value")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("created_at", "actor_email", "action", "target_type", "target_id", "detail")
    list_filter = ("action",)
    search_fields = ("actor_email", "action", "detail")
    readonly_fields = [f.name for f in AuditLog._meta.fields]

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object = None) -> bool:
        return False  # journal en lecture seule
