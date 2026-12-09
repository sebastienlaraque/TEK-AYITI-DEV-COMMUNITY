import type { ExerciseStatus, LocalRunResult, Workspace } from '../domain/exercise'
import type { ExerciseInput, ExercisesRepository, PythonRunner, TestFileInput } from './ports'

/**
 * Use cases Exercises. Délégation explicite au repository (un objet ou une classe : jamais `...repo`,
 * qui perdrait les méthodes définies sur le prototype d'une classe).
 */
export function makeExercisesUseCases(repo: ExercisesRepository, runner: PythonRunner) {
  return {
    catalog: (search?: string) => repo.catalog(search?.trim() || undefined),
    workspace: (id: string) => repo.workspace(id),
    saveDraft: (id: string, code: string) => repo.saveDraft(id, code),
    trackTime: (id: string, seconds: number) => repo.trackTime(id, Math.min(Math.max(Math.round(seconds), 1), 120)),
    submit: (id: string, code: string, final: boolean) => repo.submit(id, code, final),
    submission: (id: string) => repo.submission(id),

    /** « Exécuter » : tests visibles dans le navigateur, puis résultat transmis au professeur (client_reported). */
    async runLocally(w: Workspace, code: string): Promise<LocalRunResult> {
      const result = await runner.run({
        filename: w.exercise.studentFilename,
        code,
        tests: w.publicTests.map((t) => ({ name: t.name, content: t.content ?? '', teacherMessage: t.teacherMessage })),
      })
      if (result.status !== 'unavailable') {
        void repo.recordRun(w.exercise.id, result.passed, result.total, result.status).catch(() => undefined)
      }
      return result
    },

    /** Précharge Python dans le navigateur dès l'ouverture d'un exercice qui a des tests visibles. */
    warmUpPython: () => runner.warmUp?.(),

    // gestion (professeur / admin)
    listManaged: (mine: boolean) => repo.listManaged(mine),
    getManaged: (id: string) => repo.getManaged(id),
    create: (input: ExerciseInput) =>
      repo.create({ ...input, title: input.title.trim(), hints: input.hints?.map((h) => h.trim()).filter(Boolean) }),
    update: (id: string, version: number, input: Partial<ExerciseInput>) => repo.update(id, version, input),
    setStatus: (id: string, status: ExerciseStatus) => repo.setStatus(id, status),
    setActive: (id: string, active: boolean) => repo.setActive(id, active),
    remove: (id: string) => repo.remove(id),
    removeAll: () => repo.removeAll(),
    addTest: (id: string, input: TestFileInput) => repo.addTest(id, { ...input, name: input.name.trim() }),
    generateFiche: (content: string, path: string, hidden: boolean) => repo.generateFiche(content, path || 'test_exercice.py', hidden),
    updateTest: (testId: string, input: Partial<TestFileInput>) => repo.updateTest(testId, input),
    removeTest: (testId: string) => repo.removeTest(testId),
    verifySolution: (id: string) => repo.verifySolution(id),
    exerciseSubmissions: (id: string) => repo.exerciseSubmissions(id),
    reopen: (exerciseId: string, studentId: string) => repo.reopen(exerciseId, studentId),
    live: (exerciseId: string) => repo.live(exerciseId),
  }
}

export type ExercisesUseCases = ReturnType<typeof makeExercisesUseCases>
