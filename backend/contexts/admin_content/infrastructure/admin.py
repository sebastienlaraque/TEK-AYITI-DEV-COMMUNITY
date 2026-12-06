from django.contrib import admin

from . import models as m


@admin.register(m.Report)
class ReportAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("created_at", "target_type", "target_id", "reporter", "status", "resolved_by")
    list_filter = ("status", "target_type")
    search_fields = ("reason",)
