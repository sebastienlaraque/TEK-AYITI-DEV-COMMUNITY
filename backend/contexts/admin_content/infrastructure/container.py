from shared.infrastructure.adapters import DjangoUnitOfWork, SystemClock

from ..application.use_cases import ExerciseMetadata, Importing, Moderation, Platform
from .adapters import (
    DjangoContentGateway,
    DjangoExerciseFactory,
    DjangoPlatformReader,
    DjangoReportRepository,
    SharedAuditTrail,
    SharedSettings,
)
from .ai_metadata import ClaudeMetadataModel, DjangoMetadataCache


def moderation() -> Moderation:
    return Moderation(DjangoReportRepository(), DjangoContentGateway(), SharedAuditTrail(), DjangoUnitOfWork(),
                      SystemClock())


def platform() -> Platform:
    return Platform(DjangoPlatformReader(), SharedSettings(), SharedAuditTrail())


def exercise_metadata() -> ExerciseMetadata:
    return ExerciseMetadata(ClaudeMetadataModel(), DjangoMetadataCache())


def importing() -> Importing:
    return Importing(DjangoExerciseFactory(), SharedAuditTrail())
