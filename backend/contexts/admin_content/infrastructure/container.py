from shared.infrastructure.adapters import DjangoUnitOfWork, SystemClock

from ..application.use_cases import Importing, Moderation, Platform
from .adapters import (
    DjangoContentGateway,
    DjangoExerciseFactory,
    DjangoPlatformReader,
    DjangoReportRepository,
    SharedAuditTrail,
    SharedSettings,
)


def moderation() -> Moderation:
    return Moderation(DjangoReportRepository(), DjangoContentGateway(), SharedAuditTrail(), DjangoUnitOfWork(),
                      SystemClock())


def platform() -> Platform:
    return Platform(DjangoPlatformReader(), SharedSettings(), SharedAuditTrail())


def importing() -> Importing:
    return Importing(DjangoExerciseFactory(), SharedAuditTrail())
