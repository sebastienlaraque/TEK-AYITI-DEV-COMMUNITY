from django.contrib import admin

from . import models as m


@admin.register(m.Topic)
class TopicAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("title", "author", "reply_count", "pinned", "locked", "hidden", "last_activity_at")
    list_filter = ("pinned", "locked", "hidden")
    search_fields = ("title", "body")


@admin.register(m.Reply)
class ReplyAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("topic", "author", "hidden", "created_at")
    list_filter = ("hidden",)
    search_fields = ("body",)


@admin.register(m.Message)
class MessageAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("exercise", "student", "author", "sent_at", "read_at")
    search_fields = ("content",)
