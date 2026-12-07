"""Admin Django : exercices, tests, espaces de travail et soumissions (lecture seule pour les soumissions)."""

from django.contrib import admin

from . import models as m


class TestFileInline(admin.StackedInline):  # type: ignore[type-arg]
    model = m.TestFile
    extra = 0


@admin.register(m.Exercise)
class ExerciseAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("title", "author", "difficulty", "status", "is_active", "deleted_at", "updated_at")
    list_filter = ("status", "difficulty", "is_active")

    def get_queryset(self, request):  # type: ignore[no-untyped-def]
        return m.Exercise.all_objects.select_related("author")  # le super admin voit aussi les exercices supprimés
    search_fields = ("title", "short_description")
    autocomplete_fields = ("author",)
    readonly_fields = ("version", "created_at", "updated_at")
    inlines = [TestFileInline]


@admin.register(m.Submission)
class SubmissionAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("exercise", "student", "score", "verification", "created_at")
    list_filter = ("verification",)
    search_fields = ("exercise__title", "student__email", "student__full_name")
    readonly_fields = ("student", "exercise", "code", "score", "results", "verification", "created_at")

    def has_add_permission(self, request: object) -> bool:
        return False

    def has_change_permission(self, request: object, obj: object = None) -> bool:
        return False  # instantané figé


@admin.register(m.Workspace)
class WorkspaceAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("exercise", "student", "locked", "runs_count", "time_spent_seconds", "edited_at")
    list_filter = ("locked",)
    search_fields = ("exercise__title", "student__email")
    readonly_fields = ("code", "runs_count", "last_run_at", "last_run_passed", "last_run_total", "last_run_status")
