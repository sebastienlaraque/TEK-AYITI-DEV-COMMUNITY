from shared.infrastructure.adapters import DjangoUnitOfWork, SystemClock

from ..application.use_cases import Projects
from .repositories import DjangoFeedbackRepository, DjangoPeople, DjangoProjectRepository

people = DjangoPeople()


def projects() -> Projects:
    return Projects(DjangoProjectRepository(), DjangoFeedbackRepository(), DjangoUnitOfWork(), SystemClock())
