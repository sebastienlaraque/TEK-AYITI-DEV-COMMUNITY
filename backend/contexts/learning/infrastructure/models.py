import uuid

from django.conf import settings
from django.db import models


class Folder(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="children")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="folders")
    position = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField()

    class Meta:
        db_table = "learning_folder"
        ordering = ["position", "name"]
        indexes = [models.Index(fields=["parent", "position"], name="learning_folder_parent_idx")]
        constraints = [models.CheckConstraint(condition=~models.Q(parent=models.F("id")), name="learning_folder_not_self")]

    def __str__(self) -> str:
        return self.name


class ExercisePlacement(models.Model):
    """Rangement d'un exercice dans un dossier (un exercice est dans un dossier au plus)."""

    exercise = models.OneToOneField("exercises.Exercise", primary_key=True, on_delete=models.CASCADE,
                                    related_name="placement")
    folder = models.ForeignKey(Folder, on_delete=models.CASCADE, related_name="placements")

    class Meta:
        db_table = "learning_exercise_placement"

    def __str__(self) -> str:
        return f"{self.exercise_id} -> {self.folder_id}"
