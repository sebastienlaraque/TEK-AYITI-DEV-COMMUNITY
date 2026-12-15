"""Use cases Identity. Chaque cas gère sa transaction via UnitOfWork ; aucune dépendance au framework."""

import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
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
    SelfResetDisabled,
    User,
    UserStatus,
    WeakPassword,
)
from ..domain.otp import InvalidOtp, OtpChallenge, OtpPurpose, normalize_code
from ..domain.password_policy import password_problems
from ..domain.ports import (
    FailureCounterRepository,
    Notifier,
    OtpCodes,
    OtpRepository,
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


# --------------------------------------------------------------------------- codes OTP par e-mail
class OtpService:
    """Émet, envoie et vérifie les codes à usage unique. Seule l'empreinte du code est stockée."""

    # Au plus 10 codes faux par heure et par compte, tous codes confondus (5 essais par code ne suffisent pas :
    # on peut redemander un code chaque minute).
    GUESS_POLICY = ThrottlePolicy(email_limit=10, window=timedelta(hours=1), lock=timedelta(hours=1))

    def __init__(self, otps: OtpRepository, codes: OtpCodes, notifier: Notifier, clock: Clock,
                 counters: FailureCounterRepository) -> None:
        self.otps, self.codes, self.notifier, self.clock, self.counters = otps, codes, notifier, clock, counters

    def issue(self, user: User, purpose: OtpPurpose, *, force: bool = False) -> str | None:
        """À appeler dans une transaction. None si un code vient d'être envoyé (anti-spam)."""
        now = self.clock.now()
        current = self.otps.get(user.id, purpose)
        if current and current.in_cooldown(now) and not force:
            return None
        code = self.codes.generate()
        self.otps.replace(OtpChallenge.issue(user.id, purpose, self.codes.digest(code), now))
        return code

    def send(self, user: User, purpose: OtpPurpose, code: str | None) -> bool:
        """À appeler APRÈS la transaction : un e-mail ne s'annule pas."""
        return code is not None and self.notifier.send_otp(user.email, user.full_name, purpose, code)

    def consume(self, user: User | None, purpose: OtpPurpose, code: str) -> bool:
        """À appeler dans une transaction. True si le code est bon (il est alors supprimé) ; sinon compte l'essai."""
        challenge = self.otps.get(user.id, purpose) if user else None
        if challenge is None:
            return False
        now = self.clock.now()
        key = f"otp:{challenge.user_id}"
        counter = self.counters.get(key)
        if counter and (locked := counter.seconds_locked(now)):
            raise RateLimited(details={"retry_after": locked})
        if challenge.is_usable(now) and self.codes.matches(code, challenge.code_hash):
            self.otps.delete(challenge.user_id, purpose)
            self.counters.delete([key])
            return True
        challenge.attempts += 1
        self.otps.save_attempts(challenge)
        counter = counter or FailureCounter(key=key, count=0, window_start=now)
        counter.register_failure(now, self.GUESS_POLICY)
        self.counters.save(counter)
        return False


def _parse_email(raw: str) -> Email | None:
    try:
        return Email(raw)
    except ValidationError:
        return None


# --------------------------------------------------------------------------- inscription / connexion
@dataclass(frozen=True)
class RegisterCommand:
    email: str
    full_name: str
    password: str


@dataclass(frozen=True)
class Registration:
    user: User
    code_sent: bool
    verification_required: bool = True


class RegisterUser:
    def __init__(self, users: UserRepository, hasher: PasswordHasher, uow: UnitOfWork, otp: OtpService,
                 requires_approval: Callable[[], bool] = lambda: False, verify_email: bool = True) -> None:
        self.users, self.hasher, self.uow, self.otp = users, hasher, uow, otp
        self.requires_approval, self.verify_email = requires_approval, verify_email

    def execute(self, cmd: RegisterCommand) -> Registration:
        """Inscription d'un étudiant : l'adresse doit être confirmée par le code envoyé par e-mail.
        Le compte est en plus « en attente » si les inscriptions doivent être approuvées."""
        email = Email(cmd.email)
        status = UserStatus.PENDING if self.requires_approval() else UserStatus.ACTIVE
        # Sans envoi d'e-mails configuré, pas de code : l'adresse est acceptée telle quelle.
        user = User(id=new_id(), email=email, full_name=cmd.full_name, role=Role.STUDENT, status=status,
                    email_verified=not self.verify_email)
        _check_password(cmd.password, full_name=user.full_name, email=email)
        password_hash = self.hasher.hash(cmd.password)  # toujours calculé : même durée quel que soit le cas
        if not self.verify_email:
            # Session immédiate : impossible de masquer qu'une adresse est prise.
            with self.uow():
                if self.users.email_exists(email):
                    raise EmailAlreadyUsed()
                self.users.add(user, password_hash)
            return Registration(user, code_sent=False, verification_required=False)
        # Avec vérification par e-mail, la réponse est la même que l'adresse soit libre ou non (audit R4) :
        # - compte existant NON vérifié : on le reprend (nom, mot de passe, nouveau code). Seul le détenteur
        #   de la boîte peut le confirmer, donc personne ne peut « réserver » l'adresse d'un autre ;
        # - compte vérifié (ou désactivé) : rien n'est créé, le titulaire reçoit un e-mail d'information.
        with self.uow():
            existing = self.users.get_by_email(email)
            if existing is None:
                self.users.add(user, password_hash)
                target = user
            elif not existing.email_verified and existing.status is not UserStatus.DISABLED:
                existing.full_name = cmd.full_name
                self.users.save(existing)
                self.users.set_password_hash(existing.id, password_hash)
                target = existing
            else:
                target = None
            code = self.otp.issue(target, OtpPurpose.VERIFY_EMAIL, force=True) if target else None
        if target is None:
            assert existing is not None
            sent = existing.status is not UserStatus.DISABLED and self.otp.notifier.send_account_exists(
                existing.email, existing.full_name)
            return Registration(user, sent)
        return Registration(target, self.otp.send(target, OtpPurpose.VERIFY_EMAIL, code))


class RequestEmailVerification:
    """Renvoie le code d'inscription. Silencieux si l'adresse est inconnue ou déjà vérifiée."""

    def __init__(self, users: UserRepository, otp: OtpService, uow: UnitOfWork) -> None:
        self.users, self.otp, self.uow = users, otp, uow

    def execute(self, email: str) -> None:
        address = _parse_email(email)
        with self.uow():
            user = self.users.get_by_email(address) if address else None
            if user is None or user.email_verified or user.status is UserStatus.DISABLED:
                return
            code = self.otp.issue(user, OtpPurpose.VERIFY_EMAIL)
        self.otp.send(user, OtpPurpose.VERIFY_EMAIL, code)


class VerifyEmail:
    def __init__(self, users: UserRepository, otp: OtpService, uow: UnitOfWork) -> None:
        self.users, self.otp, self.uow = users, otp, uow

    def execute(self, email: str, code: str) -> User:
        """Confirme l'adresse ; l'appelant ouvre une session si le compte est actif."""
        clean = normalize_code(code)
        address = _parse_email(email)
        with self.uow():
            user = self.users.get_by_email(address) if address else None
            # Un compte déjà vérifié n'a plus de code : jamais de session sans code valide.
            ok = user is not None and not user.email_verified and self.otp.consume(user, OtpPurpose.VERIFY_EMAIL, clean)
            if ok and user is not None:
                user.email_verified = True
                self.users.save(user)
        # L'essai raté est enregistré AVANT de lever : une exception dans la transaction l'annulerait.
        if not ok or user is None:
            raise InvalidOtp()
        return user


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


class RequestPasswordReset:
    """Envoie un code de réinitialisation. Ne révèle jamais si l'adresse existe."""

    def __init__(self, users: UserRepository, otp: OtpService, uow: UnitOfWork, enabled: bool = True) -> None:
        self.users, self.otp, self.uow, self.enabled = users, otp, uow, enabled

    def execute(self, email: str) -> None:
        if not self.enabled:
            raise SelfResetDisabled()
        address = _parse_email(email)
        with self.uow():
            user = self.users.get_by_email(address) if address else None
            if user is None or not user.is_active:
                return
            code = self.otp.issue(user, OtpPurpose.PASSWORD_RESET)
        self.otp.send(user, OtpPurpose.PASSWORD_RESET, code)


class ResetPassword:
    def __init__(self, users: UserRepository, otp: OtpService, hasher: PasswordHasher,
                 revoker: SessionRevoker, uow: UnitOfWork, enabled: bool = True) -> None:
        self.users, self.otp, self.hasher, self.revoker, self.uow = users, otp, hasher, revoker, uow
        self.enabled = enabled

    def execute(self, email: str, code: str, new_password: str) -> None:
        if not self.enabled:
            raise SelfResetDisabled()
        clean = normalize_code(code)
        address = _parse_email(email)
        user = self.users.get_by_email(address) if address else None
        if user is None or not user.is_active:
            raise InvalidOtp()
        # Mot de passe vérifié AVANT le code : un mot de passe refusé ne consomme pas d'essai.
        _check_password(new_password, full_name=user.full_name, email=user.email)
        with self.uow():
            ok = self.otp.consume(user, OtpPurpose.PASSWORD_RESET, clean)
            if ok:
                self.users.set_password_hash(user.id, self.hasher.hash(new_password))
                self.revoker.revoke_all(user.id)
                if not user.email_verified:  # le code reçu prouve aussi la possession de l'adresse
                    user.email_verified = True
                    self.users.save(user)
        if not ok:
            raise InvalidOtp()


# --------------------------------------------------------------------------- administration
def _require_admin(users: UserRepository, actor_id: UUID) -> User:
    actor = _get_user(users, actor_id)
    if not actor.is_admin or not actor.is_active:
        raise PermissionDenied()
    return actor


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
            if target.status is UserStatus.DISABLED:
                raise ValidationError("Compte désactivé : réactivez-le avant de réinitialiser son mot de passe.",
                                      details={"status": ["disabled"]})
            self.users.set_password_hash(target.id, self.hasher.hash(password))
            self.revoker.revoke_all(target.id)
            if not target.email_verified:  # l'administrateur transmet lui-même le mot de passe à la personne
                target.email_verified = True
                self.users.save(target)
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
