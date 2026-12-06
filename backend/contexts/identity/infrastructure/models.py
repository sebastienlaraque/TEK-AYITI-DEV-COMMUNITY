import uuid
from typing import Any, ClassVar

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower


class UserManager(BaseUserManager["User"]):
    def create_user(self, email: str, password: str | None = None, **extra: Any) -> "User":
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user


class User(AbstractBaseUser):
    """Modèle de persistance. L'entité métier est contexts.identity.domain.model.User."""

    ROLES = (("student", "Étudiant"), ("mentor", "Mentor"), ("admin", "Administrateur"))
    STATUSES = (("active", "Actif"), ("pending", "En attente"), ("disabled", "Désactivé"))

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(max_length=254, unique=True)
    full_name = models.CharField(max_length=120)
    role = models.CharField(max_length=16, choices=ROLES, default="student")
    status = models.CharField(max_length=16, choices=STATUSES, default="active")
    bio = models.CharField(max_length=500, blank=True, default="")
    preferred_language = models.CharField(max_length=2, default="fr")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = ["full_name"]
    objects = UserManager()

    class Meta:
        db_table = "identity_user"
        indexes = [models.Index(fields=["role", "status"], name="identity_user_role_status_idx")]
        constraints = [
            models.CheckConstraint(condition=models.Q(role__in=["student", "mentor", "admin"]), name="identity_user_role_valid"),
            models.CheckConstraint(condition=models.Q(status__in=["active", "pending", "disabled"]),
                                   name="identity_user_status_valid"),
            models.CheckConstraint(condition=models.Q(preferred_language__in=["fr", "en", "ht"]),
                                   name="identity_user_language_valid"),
            models.UniqueConstraint(Lower("email"), name="identity_user_email_ci_unique"),
        ]

    @property
    def is_active(self) -> bool:  # type: ignore[override]
        return self.status == "active"

    def __str__(self) -> str:
        return self.email


class LoginFailure(models.Model):
    key = models.CharField(max_length=300, primary_key=True)
    count = models.PositiveIntegerField(default=0)
    window_start = models.DateTimeField()
    locked_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "identity_login_failure"

    def __str__(self) -> str:
        return self.key
