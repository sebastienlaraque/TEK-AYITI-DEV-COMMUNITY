import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class ActiveExerciseManager(models.Manager["Exercise"]):
    """Exercices non supprimés : la suppression est douce (soumissions et résultats conservés)."""

    def get_queryset(self) -> models.QuerySet["Exercise"]:
        return super().get_queryset().filter(deleted_at__isnull=True)


class Exercise(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="authored_exercises")
    title = models.CharField(max_length=200)
    short_description = models.CharField(max_length=300, blank=True, default="")
    instructions = models.TextField(blank=True, default="")
    difficulty = models.CharField(max_length=10, default="easy")
    starter_code = models.TextField(blank=True, default="")
    solution_code = models.TextField(blank=True, default="")  # JAMAIS envoyée à un étudiant
    student_filename = models.CharField(max_length=100)
    max_attempts = models.PositiveSmallIntegerField(default=3)
    status = models.CharField(max_length=12, default="draft")
    is_active = models.BooleanField(default=True)
    time_limit_minutes = models.PositiveSmallIntegerField(null=True, blank=True)
    hints = models.JSONField(default=list, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)  # suppression douce

    objects = ActiveExerciseManager()
    all_objects = models.Manager()  # noqa: DJ012 — gestionnaire (exercices supprimés compris), pas un champ

    class Meta:
        db_table = "exercises_exercise"
        base_manager_name = "all_objects"  # une soumission garde l'accès à son exercice supprimé
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "-created_at"], name="exercises_status_created_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(difficulty__in=["easy", "medium", "hard"]), name="exercises_difficulty_valid"),
            models.CheckConstraint(condition=Q(status__in=["draft", "published", "archived"]), name="exercises_status_valid"),
            models.CheckConstraint(condition=Q(max_attempts__gte=1, max_attempts__lte=100), name="exercises_attempts_range"),
        ]

    def __str__(self) -> str:
        return self.title


class TestFile(models.Model):
    __test__ = False

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    exercise = models.ForeignKey(Exercise, on_delete=models.CASCADE, related_name="test_files")
    name = models.CharField(max_length=100)
    content = models.TextField()  # le contenu d'un test caché n'est JAMAIS envoyé à un étudiant
    visibility = models.CharField(max_length=10, default="public")
    weight = models.PositiveSmallIntegerField(default=1)
    teacher_message = models.CharField(max_length=500, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "exercises_test_file"
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(visibility__in=["public", "hidden"]), name="exercises_test_visibility_valid"),
            models.CheckConstraint(condition=Q(weight__gte=1, weight__lte=100), name="exercises_test_weight_range"),
        ]

    def __str__(self) -> str:
        return self.name


class Workspace(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="workspaces")
    exercise = models.ForeignKey(Exercise, on_delete=models.CASCADE, related_name="workspaces")
    code = models.TextField(blank=True, default="")
    time_spent_seconds = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(null=True, blank=True)
    edited_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    final_seconds = models.PositiveIntegerField(null=True, blank=True)
    locked = models.BooleanField(default=False)
    extra_attempts = models.PositiveSmallIntegerField(default=0)
    runs_count = models.PositiveIntegerField(default=0)
    last_run_at = models.DateTimeField(null=True, blank=True)
    last_run_passed = models.PositiveIntegerField(null=True, blank=True)
    last_run_total = models.PositiveIntegerField(null=True, blank=True)
    last_run_status = models.CharField(max_length=30, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "exercises_workspace"
        constraints = [models.UniqueConstraint(fields=["student", "exercise"], name="exercises_workspace_unique")]
        indexes = [models.Index(fields=["exercise", "-edited_at"], name="exercises_ws_activity_idx")]

    def __str__(self) -> str:
        return f"{self.student_id}/{self.exercise_id}"


class Submission(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="submissions")
    exercise = models.ForeignKey(Exercise, on_delete=models.CASCADE, related_name="submissions")
    code = models.TextField()
    score = models.PositiveSmallIntegerField()
    results = models.JSONField()  # instantané figé : ne change jamais
    verification = models.CharField(max_length=20, default="server_verified")
    created_at = models.DateTimeField()

    class Meta:
        db_table = "exercises_submission"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["student", "exercise"], name="exercises_sub_student_ex_idx"),
            models.Index(fields=["exercise", "-created_at"], name="exercises_sub_ex_created_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(score__lte=100), name="exercises_sub_score_range"),
            models.CheckConstraint(condition=Q(verification__in=["server_verified", "client_reported"]),
                                   name="exercises_sub_verification_valid"),
        ]

    def __str__(self) -> str:
        return f"{self.exercise_id} {self.score}%"
