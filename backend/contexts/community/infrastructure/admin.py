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


class MembershipInline(admin.TabularInline):  # type: ignore[type-arg]
    model = m.Membership
    extra = 0
    autocomplete_fields = ("user",)


@admin.register(m.Community)
class CommunityAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("name", "visibility", "archived", "created_by", "created_at")
    list_filter = ("visibility", "archived")
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}
    inlines = [MembershipInline]
