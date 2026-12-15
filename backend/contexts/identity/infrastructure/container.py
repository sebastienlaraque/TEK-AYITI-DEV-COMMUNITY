"""Composition : assemble les use cases avec leurs implémentations concrètes."""

from django.conf import settings

from shared.infrastructure.adapters import DjangoUnitOfWork, SystemClock
from shared.infrastructure.audit import registration_requires_approval

from ..application import use_cases as uc
from ..domain.throttle import ThrottlePolicy
from .adapters import DjangoPasswordHasher, EmailNotifier, HmacOtpCodes, JwtSessionRevoker
from .repositories import DjangoFailureCounterRepository, DjangoOtpRepository, DjangoUserRepository

users = DjangoUserRepository()
hasher = DjangoPasswordHasher()
revoker = JwtSessionRevoker()
uow = DjangoUnitOfWork()


def _otp() -> uc.OtpService:
    return uc.OtpService(DjangoOtpRepository(), HmacOtpCodes(), EmailNotifier(), SystemClock(),
                         DjangoFailureCounterRepository())


def _policy() -> ThrottlePolicy:
    from datetime import timedelta

    cfg = settings.LOGIN_THROTTLE
    return ThrottlePolicy(email_limit=cfg["email"], ip_limit=cfg["ip"], account_limit=cfg.get("account", 50),
                          window=timedelta(minutes=cfg["window_minutes"]), lock=timedelta(minutes=cfg["lock_minutes"]))


def register() -> uc.RegisterUser:
    return uc.RegisterUser(users, hasher, uow, _otp(), registration_requires_approval,
                           verify_email=settings.EMAIL_VERIFICATION)


def request_email_verification() -> uc.RequestEmailVerification:
    return uc.RequestEmailVerification(users, _otp(), uow)


def verify_email() -> uc.VerifyEmail:
    return uc.VerifyEmail(users, _otp(), uow)


def authenticate() -> uc.AuthenticateUser:
    return uc.AuthenticateUser(users, DjangoFailureCounterRepository(), hasher, SystemClock(), uow, _policy())


def get_user() -> uc.GetUser:
    return uc.GetUser(users)


def update_profile() -> uc.UpdateProfile:
    return uc.UpdateProfile(users, uow)


def change_password() -> uc.ChangePassword:
    return uc.ChangePassword(users, hasher, revoker, uow)


def request_password_reset() -> uc.RequestPasswordReset:
    return uc.RequestPasswordReset(users, _otp(), uow, enabled=settings.PASSWORD_SELF_RESET)


def reset_password() -> uc.ResetPassword:
    return uc.ResetPassword(users, _otp(), hasher, revoker, uow, enabled=settings.PASSWORD_SELF_RESET)


def admin_reset_password() -> uc.AdminResetPassword:
    return uc.AdminResetPassword(users, hasher, revoker, uow)


def change_role() -> uc.ChangeUserRole:
    return uc.ChangeUserRole(users, revoker, uow)


def change_status() -> uc.ChangeUserStatus:
    return uc.ChangeUserStatus(users, revoker, uow)


def delete_user() -> uc.DeleteUser:
    return uc.DeleteUser(users, revoker, uow)


def list_users() -> uc.ListUsers:
    return uc.ListUsers(users)
