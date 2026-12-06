from django.contrib import admin

from . import models as m


class FeedbackInline(admin.TabularInline):  # type: ignore[type-arg]
    model = m.Feedback
    extra = 0


@admin.register(m.Project)
class ProjectAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("title", "owner", "status", "hidden", "updated_at")
    list_filter = ("status", "hidden")
    search_fields = ("title", "summary")
    inlines = [FeedbackInline]
