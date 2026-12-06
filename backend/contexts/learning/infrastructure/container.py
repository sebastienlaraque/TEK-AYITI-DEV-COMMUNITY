from shared.infrastructure.adapters import DjangoUnitOfWork, SystemClock

from ..application.use_cases import Learning
from .repositories import DjangoExerciseDirectory, DjangoFolderRepository, DjangoProgressReader


def learning() -> Learning:
    return Learning(DjangoFolderRepository(), DjangoExerciseDirectory(), DjangoProgressReader(), DjangoUnitOfWork(),
                    SystemClock())
