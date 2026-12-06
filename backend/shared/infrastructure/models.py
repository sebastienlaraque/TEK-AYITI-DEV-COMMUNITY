import uuid

from django.db import models


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class TimestampedModel(UUIDModel):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Setting(models.Model):
    """Réglage de la plateforme (clé / valeur), modifié par les administrateurs."""

    key = models.CharField(max_length=100, primary_key=True)
    value = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        db_table = "shared_setting"

    def __str__(self) -> str:
        return f"{self.key}={self.value}"


class AuditLog(models.Model):
    """Journal d'audit : qui a fait quoi, quand. Jamais de mot de passe ni de contenu sensible dans `detail`."""

    id = models.BigAutoField(primary_key=True)
    actor_id = models.UUIDField(null=True, blank=True)
    actor_email = models.CharField(max_length=254, blank=True, default="")
    action = models.CharField(max_length=60)
    target_type = models.CharField(max_length=40, blank=True, default="")
    target_id = models.CharField(max_length=64, blank=True, default="")
    detail = models.CharField(max_length=500, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "shared_audit_log"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["actor_id", "-created_at"], name="shared_audit_actor_idx"),
                   models.Index(fields=["action", "-created_at"], name="shared_audit_action_idx")]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.actor_email} {self.action}"
