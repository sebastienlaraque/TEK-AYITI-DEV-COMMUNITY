from shared.infrastructure.adapters import DjangoUnitOfWork, SystemClock

from ..application.use_cases import Communities, Conversations, Forum
from .repositories import (
    DjangoCommunityRepository,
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
    return Forum(DjangoTopicRepository(), DjangoReplyRepository(), DjangoUnitOfWork(), SystemClock(),
                 DjangoCommunityRepository())


def communities() -> Communities:
    return Communities(DjangoCommunityRepository(), people, DjangoUnitOfWork(), SystemClock())
