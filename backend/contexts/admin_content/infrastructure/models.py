import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class GeneratedMetadata(models.Model):
    """Cache des métadonnées générées, par empreinte du contexte : un exercice inchangé n'est jamais régénéré."""

    fingerprint = models.CharField(max_length=64, primary_key=True)
    payload = models.JSONField()
    source = models.CharField(max_length=10)  # ai | rules
    model = models.CharField(max_length=60, blank=True, default="")
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "admin_content_generated_metadata"

    def __str__(self) -> str:
        return f"{self.fingerprint[:12]} ({self.source})"


class Report(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    target_type = models.CharField(max_length=20)
    target_id = models.UUIDField()
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reports")
    reason = models.CharField(max_length=500)
    status = models.CharField(max_length=12, default="open")
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    resolved_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=500, blank=True, default="")
    created_at = models.DateTimeField()

    class Meta:
        db_table = "admin_content_report"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "-created_at"], name="admin_report_status_idx"),
                   models.Index(fields=["target_type", "target_id"], name="admin_report_target_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(target_type__in=["topic", "reply", "project", "feedback"]),
                                   name="admin_report_target_valid"),
            models.CheckConstraint(condition=Q(status__in=["open", "resolved", "dismissed"]), name="admin_report_status_valid"),
        ]

    def __str__(self) -> str:
        return f"{self.target_type}:{self.target_id} ({self.status})"
