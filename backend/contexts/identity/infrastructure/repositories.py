from uuid import UUID

from django.contrib.auth.hashers import make_password
from django.db.models import Q
from django.utils import timezone

from ..domain.model import Email, Role, User, UserStatus
from ..domain.otp import OtpChallenge, OtpPurpose
from ..domain.throttle import FailureCounter
from . import models as m


def to_domain(row: m.User) -> User:
    return User(
        id=row.id, email=Email(row.email), full_name=row.full_name, role=Role(row.role),
        status=UserStatus(row.status), bio=row.bio, created_at=row.created_at,
        preferred_language=row.preferred_language, group_name=row.group_name, avatar_version=row.avatar_version,
        email_verified=row.email_verified_at is not None,
    )


class DjangoUserRepository:
    def get(self, user_id: UUID) -> User | None:
        row = m.User.objects.filter(pk=user_id).first()
        return to_domain(row) if row else None

    def get_by_email(self, email: Email) -> User | None:
        row = m.User.objects.filter(email__iexact=email.value).first()
        return to_domain(row) if row else None

    def email_exists(self, email: Email) -> bool:
        return m.User.objects.filter(email__iexact=email.value).exists()

    def add(self, user: User, password_hash: str) -> None:
        m.User.objects.create(
            id=user.id, email=user.email.value, full_name=user.full_name, role=user.role.value,
            status=user.status.value, bio=user.bio, preferred_language=user.preferred_language,
            password=password_hash, email_verified_at=timezone.now() if user.email_verified else None,
        )

    def save(self, user: User) -> None:
        m.User.objects.filter(pk=user.id).update(
            full_name=user.full_name, role=user.role.value, status=user.status.value, bio=user.bio,
            preferred_language=user.preferred_language, group_name=user.group_name,
        )
        if user.email_verified:  # une adresse vérifiée le reste ; on garde la date de la première vérification
            m.User.objects.filter(pk=user.id, email_verified_at__isnull=True).update(email_verified_at=timezone.now())
        if user.role is not Role.ADMIN:  # un compte rétrogradé perd aussi l'accès à l'admin Django
            m.User.objects.filter(pk=user.id, is_superuser=True).update(is_superuser=False)

    def lock_for_update(self, user_id: UUID) -> User | None:
        row = m.User.objects.select_for_update().filter(pk=user_id).first()
        return to_domain(row) if row else None

    def password_hash(self, user_id: UUID) -> str | None:
        return m.User.objects.filter(pk=user_id).values_list("password", flat=True).first()

    def set_password_hash(self, user_id: UUID, password_hash: str) -> None:
        m.User.objects.filter(pk=user_id).update(password=password_hash)

    def count_active_with_role(self, role: Role) -> int:
        # Lignes VERROUILLÉES (appel toujours dans une transaction) : deux administrateurs qui se retirent les droits
        # en même temps ne peuvent pas tous deux voir « 2 administrateurs » et laisser la plateforme sans aucun.
        rows = m.User.objects.select_for_update().filter(role=role.value, status=UserStatus.ACTIVE.value)
        return len(rows.values_list("id", flat=True))

    def soft_delete(self, user_id: UUID) -> None:
        m.User.objects.filter(pk=user_id).update(
            status=UserStatus.DISABLED.value, is_superuser=False, deleted_at=timezone.now(),
            email=f"supprime-{user_id}@comptes-supprimes.invalid", bio="", group_name="",
            avatar=None, avatar_mime="", password=make_password(None))  # hash inutilisable

    def list(self, *, role: Role | None, search: str | None, offset: int, limit: int) -> tuple[list[User], int]:
        qs = m.User.objects.filter(deleted_at__isnull=True).order_by("full_name", "id")
        if role:
            qs = qs.filter(role=role.value)
        if search:
            qs = qs.filter(Q(full_name__icontains=search) | Q(email__icontains=search))
        return [to_domain(r) for r in qs[offset:offset + limit]], qs.count()


class DjangoFailureCounterRepository:
    def get(self, key: str) -> FailureCounter | None:
        row = m.LoginFailure.objects.select_for_update().filter(pk=key).first()
        if row is None:
            return None
        return FailureCounter(key=row.key, count=row.count, window_start=row.window_start, locked_until=row.locked_until)

    def save(self, counter: FailureCounter) -> None:
        m.LoginFailure.objects.update_or_create(
            key=counter.key,
            defaults={"count": counter.count, "window_start": counter.window_start, "locked_until": counter.locked_until},
        )

    def delete(self, keys: list[str]) -> None:
        m.LoginFailure.objects.filter(key__in=keys).delete()


class DjangoOtpRepository:
    def get(self, user_id: UUID, purpose: OtpPurpose) -> OtpChallenge | None:
        row = m.EmailOtp.objects.select_for_update().filter(user_id=user_id, purpose=purpose.value).first()
        if row is None:
            return None
        return OtpChallenge(user_id=row.user_id, purpose=OtpPurpose(row.purpose), code_hash=row.code_hash,
                            created_at=row.created_at, expires_at=row.expires_at, attempts=row.attempts)

    def replace(self, challenge: OtpChallenge) -> None:
        m.EmailOtp.objects.update_or_create(
            user_id=challenge.user_id, purpose=challenge.purpose.value,
            defaults={"code_hash": challenge.code_hash, "attempts": challenge.attempts,
                      "created_at": challenge.created_at, "expires_at": challenge.expires_at},
        )

    def save_attempts(self, challenge: OtpChallenge) -> None:
        m.EmailOtp.objects.filter(user_id=challenge.user_id, purpose=challenge.purpose.value).update(
            attempts=challenge.attempts)

    def delete(self, user_id: UUID, purpose: OtpPurpose) -> None:
        m.EmailOtp.objects.filter(user_id=user_id, purpose=purpose.value).delete()
