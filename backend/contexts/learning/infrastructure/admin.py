from django.contrib import admin

from . import models as m


@admin.register(m.Folder)
class FolderAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("name", "parent", "owner", "position", "created_at")
    search_fields = ("name",)


@admin.register(m.ExercisePlacement)
class PlacementAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("exercise", "folder")
