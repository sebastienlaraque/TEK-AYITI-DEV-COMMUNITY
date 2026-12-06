from shared.infrastructure.adapters import DjangoUnitOfWork, SystemClock

from ..application import use_cases as uc
from ..domain.ports import CodeExecutor
from .executor_client import HttpCodeExecutor
from .repositories import (
    DjangoExerciseRepository,
    DjangoSubmissionRepository,
    DjangoTestFileRepository,
    DjangoWorkspaceRepository,
)

repos = uc.Repos(DjangoExerciseRepository(), DjangoTestFileRepository(), DjangoWorkspaceRepository(),
                 DjangoSubmissionRepository())
uow = DjangoUnitOfWork()


class _ExecutorSlot:
    """Point de substitution de l'exécuteur (les tests d'intégration y placent un faux)."""

    override: CodeExecutor | None = None


def executor() -> CodeExecutor:
    return _ExecutorSlot.override or HttpCodeExecutor()


def manage() -> uc.ManageExercises:
    return uc.ManageExercises(repos, uow, executor())


def student() -> uc.StudentExercises:
    return uc.StudentExercises(repos, uow, SystemClock(), executor())


def submissions() -> uc.Submissions:
    return uc.Submissions(repos, uow)
