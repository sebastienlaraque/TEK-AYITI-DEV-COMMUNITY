"""Use cases Identity. Chaque cas gère sa transaction via UnitOfWork ; aucune dépendance au framework."""

import secrets
from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from shared.application.ports import Clock, UnitOfWork
from shared.domain.errors import NotFound, PermissionDenied, RateLimited, ValidationError
from shared.domain.ids import new_id

from ..domain.model import (
    Email,
    EmailAlreadyUsed,
    InvalidCredentials,
    LastAdminRequired,
    Role,
    User,
    UserStatus,
    WeakPassword,
)
from ..domain.password_policy import password_problems
from ..domain.ports import (
    FailureCounterRepository,
    PasswordHasher,
    SessionRevoker,
    UserRepository,
)
from ..domain.throttle import FailureCounter, ThrottlePolicy


def _check_password(password: str, *, full_name: str, email: Email) -> None:
    problems = password_problems(password, full_name=full_name, email=email.value)
    if problems:
        raise WeakPassword(problems[0], details={"password": problems})


def _get_user(users: UserRepository, user_id: UUID) -> User:
    user = users.get(user_id)
    if user is None:
        raise NotFound("Utilisateur introuvable.")
    return user


# --------------------------------------------------------------------------- inscription / connexion
@dataclass(frozen=True)
class RegisterCommand:
    email: str
    full_name: str
    password: str


@dataclass(frozen=True)
class Registration:
    user: User


class RegisterUser:
    def __init__(self, users: UserRepository, hasher: PasswordHasher, uow: UnitOfWork,
                 requires_approval: Callable[[], bool] = lambda: False) -> None:
        self.users, self.hasher, self.uow, self.requires_approval = users, hasher, uow, requires_approval

    def execute(self, cmd: RegisterCommand) -> Registration:
        """Inscription d'un étudiant, sans code par e-mail : le compte est actif tout de suite, ou « en attente »
        si les inscriptions doivent être approuvées par un administrateur."""
        email = Email(cmd.email)
        status = UserStatus.PENDING if self.requires_approval() else UserStatus.ACTIVE
        user = User(id=new_id(), email=email, full_name=cmd.full_name, role=Role.STUDENT, status=status)
        _check_password(cmd.password, full_name=user.full_name, email=email)
        password_hash = self.hasher.hash(cmd.password)
        with self.uow():
            if self.users.email_exists(email):
                raise EmailAlreadyUsed()
            self.users.add(user, password_hash)
        return Registration(user)


@dataclass(frozen=True)
class LoginCommand:
    email: str
    password: str
    ip: str


class AuthenticateUser:
    def __init__(self, users: UserRepository, counters: FailureCounterRepository, hasher: PasswordHasher,
                 clock: Clock, uow: UnitOfWork, policy: ThrottlePolicy | None = None) -> None:
        self.users, self.counters, self.hasher = users, counters, hasher
        self.clock, self.uow, self.policy = clock, uow, policy or ThrottlePolicy()

    def execute(self, cmd: LoginCommand) -> User:
        try:
            email: Email | None = Email(cmd.email)
        except ValidationError:
            email = None
        keys = [f"ip:{cmd.ip}"] + ([f"emailip:{email.value}|{cmd.ip}", f"email:{email.value}"] if email else [])
        now = self.clock.now()
        with self.uow():
            locked = max((c.seconds_locked(now) for k in keys if (c := self.counters.get(k))), default=0)
            if locked:
                raise RateLimited(details={"retry_after": locked})
            user = self.users.get_by_email(email) if email else None
            stored = self.users.password_hash(user.id) if user else None
            failed = not self.hasher.verify(cmd.password, stored) or user is None
            if failed:
                # Enregistré AVANT de lever : une exception dans la transaction annulerait le compteur.
                for key in keys:
                    counter = self.counters.get(key) or FailureCounter(key=key, count=0, window_start=now)
                    counter.register_failure(now, self.policy)
                    self.counters.save(counter)
            else:
                self.counters.delete(keys)
        if failed or user is None:
            raise InvalidCredentials()
        user.ensure_can_log_in()
        return user


class GetUser:
    def __init__(self, users: UserRepository) -> None:
        self.users = users

    def execute(self, user_id: UUID) -> User:
        return _get_user(self.users, user_id)


# --------------------------------------------------------------------------- profil et mot de passe
@dataclass(frozen=True)
class UpdateProfileCommand:
    user_id: UUID
    full_name: str | None = None
    bio: str | None = None
    preferred_language: str | None = None
    group_name: str | None = None


class UpdateProfile:
    def __init__(self, users: UserRepository, uow: UnitOfWork) -> None:
        self.users, self.uow = users, uow

    def execute(self, cmd: UpdateProfileCommand) -> User:
        with self.uow():
            user = _get_user(self.users, cmd.user_id)
            user.update_profile(full_name=cmd.full_name, bio=cmd.bio, preferred_language=cmd.preferred_language,
                                group_name=cmd.group_name)
            self.users.save(user)
        return user


class ChangePassword:
    def __init__(self, users: UserRepository, hasher: PasswordHasher, revoker: SessionRevoker, uow: UnitOfWork) -> None:
        self.users, self.hasher, self.revoker, self.uow = users, hasher, revoker, uow

    def execute(self, user_id: UUID, current: str, new: str) -> None:
        with self.uow():
            user = _get_user(self.users, user_id)
            if not self.hasher.verify(current, self.users.password_hash(user_id)):
                raise InvalidCredentials("Mot de passe actuel incorrect.")
            _check_password(new, full_name=user.full_name, email=user.email)
            self.users.set_password_hash(user_id, self.hasher.hash(new))
            self.revoker.revoke_all(user_id)


# --------------------------------------------------------------------------- administration
def _require_admin(users: UserRepository, actor_id: UUID) -> User:
    actor = _get_user(users, actor_id)
    if not actor.is_admin or not actor.is_active:
        raise PermissionDenied()
    return actor


def _ensure_can_administer(users: UserRepository, actor_id: UUID, target_id: UUID) -> None:
    """Un administrateur ordinaire ne touche pas au super administrateur (audit P6) : sinon il pourrait lui
    réinitialiser son mot de passe (et le recevoir), le rétrograder, le désactiver ou le supprimer."""
    if users.is_superadmin(target_id) and not users.is_superadmin(actor_id):
        raise PermissionDenied("Seul un super administrateur peut modifier le compte d'un super administrateur.")


class ChangeUserRole:
    def __init__(self, users: UserRepository, revoker: SessionRevoker, uow: UnitOfWork) -> None:
        self.users, self.revoker, self.uow = users, revoker, uow

    def execute(self, actor_id: UUID, target_id: UUID, role: str) -> User:
        try:
            new_role = Role(role)
        except ValueError as exc:
            raise ValidationError("Rôle inconnu.", details={"role": ["invalid"]}) from exc
        with self.uow():
            _require_admin(self.users, actor_id)
            target = self.users.lock_for_update(target_id)
            if target is None:
                raise NotFound("Utilisateur introuvable.")
            _ensure_can_administer(self.users, actor_id, target.id)
            if target.is_admin and target.is_active and new_role is not Role.ADMIN \
                    and self.users.count_active_with_role(Role.ADMIN) <= 1:
                raise LastAdminRequired()
            if target.change_role(new_role):
                self.users.save(target)
                self.revoker.revoke_all(target.id)
        return target


_TEMP_ALPHABET = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sans 0/O, 1/l/I


def temporary_password() -> str:
    """Mot de passe provisoire lisible (« Xk7m-p4Qz-9tRw-b3Nc »), conforme à la politique de mots de passe."""
    while True:
        raw = "-".join("".join(secrets.choice(_TEMP_ALPHABET) for _ in range(4)) for _ in range(4))
        if any(c.isdigit() for c in raw) and any(c.isalpha() for c in raw) and not password_problems(raw):
            return raw


class AdminResetPassword:
    """Un administrateur actif réinitialise le mot de passe d'un autre compte : mot de passe provisoire affiché une
    seule fois à l'administrateur, sessions du compte fermées. Jamais pour soi-même (passer par son profil)."""

    def __init__(self, users: UserRepository, hasher: PasswordHasher, revoker: SessionRevoker, uow: UnitOfWork) -> None:
        self.users, self.hasher, self.revoker, self.uow = users, hasher, revoker, uow

    def execute(self, actor_id: UUID, target_id: UUID) -> tuple[User, str]:
        if actor_id == target_id:
            raise ValidationError("Pour votre propre compte, utilisez « Changer mon mot de passe » dans votre profil.",
                                  details={"user": ["self"]})
        password = temporary_password()
        with self.uow():
            _require_admin(self.users, actor_id)
            target = self.users.lock_for_update(target_id)
            if target is None:
                raise NotFound("Utilisateur introuvable.")
            _ensure_can_administer(self.users, actor_id, target.id)
            if target.status is UserStatus.DISABLED:
                raise ValidationError("Compte désactivé : réactivez-le avant de réinitialiser son mot de passe.",
                                      details={"status": ["disabled"]})
            self.users.set_password_hash(target.id, self.hasher.hash(password))
            self.revoker.revoke_all(target.id)
        return target, password


class ChangeUserStatus:
    def __init__(self, users: UserRepository, revoker: SessionRevoker, uow: UnitOfWork) -> None:
        self.users, self.revoker, self.uow = users, revoker, uow

    def execute(self, actor_id: UUID, target_id: UUID, status: str) -> User:
        try:
            new_status = UserStatus(status)
        except ValueError as exc:
            raise ValidationError("Statut inconnu.", details={"status": ["invalid"]}) from exc
        with self.uow():
            _require_admin(self.users, actor_id)
            target = self.users.lock_for_update(target_id)
            if target is None:
                raise NotFound("Utilisateur introuvable.")
            _ensure_can_administer(self.users, actor_id, target.id)
            if target.is_admin and target.is_active and new_status is not UserStatus.ACTIVE \
                    and self.users.count_active_with_role(Role.ADMIN) <= 1:
                raise LastAdminRequired()
            if target.change_status(new_status):
                self.users.save(target)
                self.revoker.revoke_all(target.id)
        return target


class DeleteUser:
    """Suppression douce par un administrateur : jamais soi-même, jamais le dernier administrateur actif."""

    def __init__(self, users: UserRepository, revoker: SessionRevoker, uow: UnitOfWork) -> None:
        self.users, self.revoker, self.uow = users, revoker, uow

    def execute(self, actor_id: UUID, target_id: UUID) -> None:
        with self.uow():
            _require_admin(self.users, actor_id)
            if actor_id == target_id:
                raise ValidationError("Vous ne pouvez pas supprimer votre propre compte.")
            target = self.users.lock_for_update(target_id)
            if target is None:
                raise NotFound("Utilisateur introuvable.")
            _ensure_can_administer(self.users, actor_id, target.id)
            if target.is_admin and target.is_active and self.users.count_active_with_role(Role.ADMIN) <= 1:
                raise LastAdminRequired()
            self.users.soft_delete(target.id)
            self.revoker.revoke_all(target.id)


class ListUsers:
    def __init__(self, users: UserRepository) -> None:
        self.users = users

    def execute(self, actor_id: UUID, *, role: str | None = None, search: str | None = None,
                offset: int = 0, limit: int = 20) -> tuple[list[User], int]:
        _require_admin(self.users, actor_id)
        try:
            role_filter = Role(role) if role else None
        except ValueError as exc:
            raise ValidationError("Rôle inconnu.", details={"role": ["invalid"]}) from exc
        return self.users.list(role=role_filter, search=search, offset=offset, limit=min(max(limit, 1), 100))
