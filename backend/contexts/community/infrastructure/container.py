from shared.infrastructure.adapters import DjangoUnitOfWork, SystemClock

from ..application.use_cases import Conversations, Forum
from .repositories import (
    DjangoExerciseLookup,
    DjangoMessageRepository,
    DjangoPeople,
    DjangoReplyRepository,
    DjangoTopicRepository,
)

people = DjangoPeople()
exercises = DjangoExerciseLookup()


def conversations() -> Conversations:
    return Conversations(DjangoMessageRepository(), exercises, people, DjangoUnitOfWork(), SystemClock())


def forum() -> Forum:
    return Forum(DjangoTopicRepository(), DjangoReplyRepository(), DjangoUnitOfWork(), SystemClock())
