import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class Project(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="projects")
    title = models.CharField(max_length=120)
    summary = models.CharField(max_length=300)
    description = models.TextField(blank=True, default="")
    repo_url = models.URLField(max_length=300, blank=True, default="")
    demo_url = models.URLField(max_length=300, blank=True, default="")
    tech = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=12, default="draft")
    hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        db_table = "projects_project"
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["status", "-updated_at"], name="projects_status_updated_idx")]
        constraints = [models.CheckConstraint(condition=Q(status__in=["draft", "published"]), name="projects_status_valid")]

    def __str__(self) -> str:
        return self.title


class Star(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="stars")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="project_stars")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "projects_star"
        constraints = [models.UniqueConstraint(fields=["project", "user"], name="projects_star_unique")]

    def __str__(self) -> str:
        return f"{self.user_id} ★ {self.project_id}"


class Feedback(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="feedback")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="project_feedback")
    body = models.TextField()
    created_at = models.DateTimeField()

    class Meta:
        db_table = "projects_feedback"
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return self.body[:40]
