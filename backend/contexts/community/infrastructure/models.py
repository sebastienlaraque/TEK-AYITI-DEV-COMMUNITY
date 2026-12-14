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
    community = models.ForeignKey("Community", null=True, blank=True, on_delete=models.PROTECT, related_name="topics")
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


class _CommunityManager(models.Manager["Community"]):
    def get_queryset(self) -> models.QuerySet["Community"]:
        return super().get_queryset().defer("image")  # image lue seulement par sa vue dédiée (values_list)


class Community(models.Model):
    """Espace de discussion créé par un administrateur (classe, promotion, thème…)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=70, unique=True)
    description = models.CharField(max_length=500, blank=True, default="")
    visibility = models.CharField(max_length=10, default="open")
    archived = models.BooleanField(default=False)
    # Validation : approved (admin direct, ou demande approuvée), pending (demande d'un professeur), rejected.
    approval_status = models.CharField(max_length=10, default="approved")
    category = models.CharField(max_length=50, blank=True, default="")
    objective = models.CharField(max_length=300, blank=True, default="")
    rules = models.TextField(blank=True, default="")
    rejection_reason = models.CharField(max_length=500, blank=True, default="")
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")  # administrateur ayant approuvé / refusé
    decided_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="communities_created")
    manager = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="communities_managed")  # responsable
    image = models.BinaryField(null=True, blank=True, editable=False)  # ré-encodée (WebP 256 px)
    image_version = models.PositiveIntegerField(default=0, editable=False)
    created_at = models.DateTimeField()
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, through="Membership", through_fields=("community", "user"),
                                     related_name="communities")

    objects = _CommunityManager()

    class Meta:
        db_table = "community_community"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(condition=models.Q(visibility__in=["open", "closed"]),
                                   name="community_visibility_valid"),
            models.CheckConstraint(condition=models.Q(approval_status__in=["pending", "approved", "rejected"]),
                                   name="community_approval_status_valid"),
        ]

    def __str__(self) -> str:
        return self.name


class Membership(models.Model):
    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="community_memberships")
    status = models.CharField(max_length=10, default="approved")  # pending | approved | rejected
    joined_at = models.DateTimeField(auto_now_add=True)  # date de la demande
    decided_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")

    class Meta:
        db_table = "community_membership"
        indexes = [models.Index(fields=["community", "status"], name="community_member_status_idx")]
        constraints = [
            models.UniqueConstraint(fields=["community", "user"], name="community_membership_unique"),  # pas de doublon
            models.CheckConstraint(condition=models.Q(status__in=["pending", "approved", "rejected"]),
                                   name="community_membership_status_valid"),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} ∈ {self.community_id}"
