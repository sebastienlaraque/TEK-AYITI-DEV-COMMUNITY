import uuid

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.db import models


class Message(models.Model):
    """Discussion privée liée à UN exercice et à UN étudiant (avec l'auteur de l'exercice et les admins)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    exercise = models.ForeignKey("exercises.Exercise", on_delete=models.CASCADE, related_name="messages")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversations")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="messages_sent")
    content = models.TextField()
    sent_at = models.DateTimeField()
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "community_message"
        ordering = ["sent_at", "id"]
        indexes = [models.Index(fields=["exercise", "student", "sent_at"], name="community_msg_thread_idx")]

    def __str__(self) -> str:
        return self.content[:40]


class Topic(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="topics")
    exercise = models.ForeignKey("exercises.Exercise", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="topics")
    title = models.CharField(max_length=200)
    body = models.TextField()
    tags = models.JSONField(default=list, blank=True)
    pinned = models.BooleanField(default=False)
    locked = models.BooleanField(default=False)
    hidden = models.BooleanField(default=False)
    solution = models.ForeignKey("Reply", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reply_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    last_activity_at = models.DateTimeField()

    class Meta:
        db_table = "community_topic"
        ordering = ["-pinned", "-last_activity_at"]
        indexes = [models.Index(fields=["-pinned", "-last_activity_at"], name="community_topic_feed_idx"),
                   GinIndex(fields=["tags"], name="community_topic_tags_idx")]

    def __str__(self) -> str:
        return self.title


class Reply(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="replies")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="replies")
    body = models.TextField()
    hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        db_table = "community_reply"
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return self.body[:40]
