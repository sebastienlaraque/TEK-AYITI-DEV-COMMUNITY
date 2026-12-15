import uuid
from typing import Any, ClassVar

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone


class UserManager(BaseUserManager["User"]):
    def get_queryset(self) -> models.QuerySet["User"]:
        # La photo (BinaryField) n'est lue que par sa vue dédiée (values_list) : ne pas la charger à chaque
        # requête authentifiée ni pour chaque ligne d'une liste.
        return super().get_queryset().defer("avatar")

    def create_user(self, email: str, password: str | None = None, **extra: Any) -> "User":
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **extra: Any) -> "User":
        """`manage.py createsuperuser` : compte administrateur de la plateforme ET de l'admin Django."""
        from contexts.identity.domain.password_policy import password_problems

        if not password or password_problems(password):
            raise ValueError("Mot de passe trop faible : 12 caractères minimum, lettres et chiffres.")
        extra.update(role="admin", status="active", is_superuser=True)
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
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
    group_name = models.CharField(max_length=100, blank=True, default="")  # classe ou groupe (étudiants)
    avatar = models.BinaryField(null=True, blank=True, editable=False)  # image déjà redimensionnée (PNG/JPEG/WebP)
    avatar_mime = models.CharField(max_length=20, blank=True, default="", editable=False)
    avatar_version = models.PositiveIntegerField(default=0, editable=False)
    last_activity_at = models.DateTimeField(null=True, blank=True, editable=False)
    # Incrémenté à chaque révocation (mot de passe changé ou réinitialisé, rôle, statut) : les jetons d'accès
    # portent la version (« sv ») et ceux d'une version antérieure sont refusés tout de suite (audit F3).
    session_version = models.PositiveIntegerField(default=0, editable=False)
    deleted_at = models.DateTimeField(null=True, blank=True, editable=False)  # suppression douce
    # Adresse confirmée par code OTP. Par défaut « maintenant » : seuls les comptes créés par l'inscription
    # publique démarrent à NULL (le dépôt l'impose) ; comptes existants, admins et superadmin restent valides.
    email_verified_at = models.DateTimeField(null=True, blank=True, default=timezone.now)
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

    @property
    def is_staff(self) -> bool:
        """Accès à l'admin Django : super administrateurs actifs uniquement."""
        return self.is_active and self.is_superuser and self.role == "admin"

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


class EmailOtp(models.Model):
    """Code à usage unique envoyé par e-mail. Seule l'empreinte HMAC est stockée, jamais le code."""

    PURPOSES = (("verify_email", "Vérification de l'adresse"), ("password_reset", "Mot de passe oublié"))

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="email_otps")
    purpose = models.CharField(max_length=20, choices=PURPOSES)
    code_hash = models.CharField(max_length=128)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "identity_email_otp"
        constraints = [
            models.UniqueConstraint(fields=["user", "purpose"], name="identity_email_otp_one_per_purpose"),
            models.CheckConstraint(condition=models.Q(purpose__in=["verify_email", "password_reset"]),
                                   name="identity_email_otp_purpose_valid"),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} · {self.purpose}"
