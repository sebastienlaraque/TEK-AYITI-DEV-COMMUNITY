import type { ExerciseInput, ExercisesRepository, PythonRunner, SubmitOutcome, TestFileInput } from '@/features/exercises/application/ports'
import type { CatalogEntry, LocalRunResult, ManagedExercise, TestFile, Workspace } from '@/features/exercises/domain/exercise'
import { ApiError } from '@/shared/lib/http'

export const EX_ID = '33333333-3333-4333-8333-333333333333'

export function makeWorkspace(over: Partial<Workspace> = {}): Workspace {
  return {
    exercise: {
      id: EX_ID, title: 'Calculer un total', shortDescription: 'Écrire total()', instructions: 'Écrivez total(a, b).',
      difficulty: 'easy', studentFilename: 'calc.py', maxAttempts: 2, status: 'published', isActive: true,
      timeLimitMinutes: null, hints: ['Pensez à return'],
    },
    code: 'def total(a, b):\n    pass\n', starterCode: 'def total(a, b):\n    pass\n',
    publicTests: [{ id: 't1', name: 'Base', visibility: 'public', weight: 1, teacherMessage: 'Relisez la consigne', content: 'from calc import total' }],
    hiddenTestCount: 1, attemptsUsed: 0, attemptsAllowed: 2, bestScore: null, submissions: [],
    timeSpentSeconds: 0, locked: false, submittedAt: null, finalSeconds: null, savedAt: null, startedAt: null, ...over,
  }
}

export class FakeExercisesRepository implements ExercisesRepository {
  ws = makeWorkspace()
  managed: ManagedExercise[] = []
  tests: TestFile[] = []
  calls: string[] = []

  async catalog(): Promise<CatalogEntry[]> {
    return [{ ...this.ws.exercise, bestScore: this.ws.bestScore, attemptsUsed: this.ws.attemptsUsed }]
  }
  async workspace() { return structuredClone(this.ws) }
  async saveDraft(_id: string, code: string) { this.calls.push(`draft:${code}`); return { ...this.ws, savedAt: new Date() } }
  async trackTime() { return this.ws }
  async recordRun(_id: string, passed: number, total: number) { this.calls.push(`run:${passed}/${total}`) }
  async submit(_id: string, code: string, final: boolean): Promise<SubmitOutcome> {
    if (this.ws.attemptsUsed >= this.ws.attemptsAllowed) {
      throw new ApiError(409, { code: 'attempts_exhausted', message: 'Vous avez utilisé toutes vos tentatives pour cet exercice.', details: {} })
    }
    const score = code.includes('return a + b') ? 100 : 50
    this.ws.attemptsUsed += 1
    this.ws.locked = final
    const submission = { id: `s${this.ws.attemptsUsed}`, score, createdAt: new Date(), status: 'completed', verification: 'server_verified' as const, studentId: 'me', exerciseId: EX_ID }
    this.ws.submissions.unshift(submission)
    this.ws.bestScore = Math.max(this.ws.bestScore ?? 0, score)
    return {
      submission, attemptsUsed: this.ws.attemptsUsed, attemptsAllowed: this.ws.attemptsAllowed, locked: final,
      result: { status: 'completed', score, message: score === 100 ? 'Bravo, tous les tests sont réussis !' : 'Courage !', error: null,
        public: [{ name: 'Base', teacherMessage: '', stdout: '', tests: [{ name: 'test_a', outcome: 'passed', message: '' }] }],
        hidden: { passed: score === 100 ? 2 : 1, total: 2 }, hints: score === 100 ? [] : ['Pensez aux cas limites.'] },
    }
  }
  async submission(id: string) { const s = this.ws.submissions.find((x) => x.id === id)!; return { ...s, code: 'x', result: {} } }
  async listManaged() { return structuredClone(this.managed) }
  async getManaged(id: string) { return { exercise: this.managed.find((m) => m.id === id)!, tests: this.tests } }
  async create(input: ExerciseInput) {
    const m: ManagedExercise = {
      ...makeWorkspace().exercise, id: crypto.randomUUID(), title: input.title, studentFilename: input.studentFilename, status: 'draft',
      hints: input.hints ?? [], starterCode: input.starterCode ?? '', solutionCode: input.solutionCode ?? '', authorId: 'me', version: 1, canEdit: true,
    }
    this.managed.push(m)
    return m
  }
  async update(id: string, version: number, input: Partial<ExerciseInput>) {
    const m = this.managed.find((x) => x.id === id)!
    Object.assign(m, input, { version: version + 1 })
    return m
  }
  async setStatus(id: string, status: ManagedExercise['status']) {
    if (status === 'published' && this.tests.length === 0) {
      throw new ApiError(409, { code: 'no_tests', message: 'Ajoutez au moins un fichier de test avant de publier.', details: {} })
    }
    const m = this.managed.find((x) => x.id === id)!
    m.status = status
    return m
  }
  async setActive(id: string, active: boolean) { const m = this.managed.find((x) => x.id === id)!; m.isActive = active; return m }
  async remove(id: string) { this.managed = this.managed.filter((m) => m.id !== id) }
  async removeAll() { this.managed = [] }
  async addTest(_id: string, input: TestFileInput) {
    const t: TestFile = { id: crypto.randomUUID(), name: input.name, visibility: input.visibility ?? 'public', weight: input.weight ?? 1, teacherMessage: input.teacherMessage ?? '', content: input.content }
    this.tests.push(t)
    return t
  }
  async updateTest(testId: string, input: Partial<TestFileInput>) { const t = this.tests.find((x) => x.id === testId)!; Object.assign(t, input); return t }
  async generateFiche(content: string, _path: string, _hidden: boolean) {
    return { title: 'Calculer la somme', description: 'Écrire une fonction qui additionne deux nombres.',
      instructions: `1. Fichier solution.py\n2. def somme(a, b)\n3. Exemple : somme(2, 3) → 5`, starterCode: 'def somme(a, b):\n    ...',
      studentFilename: 'solution.py', testFormat: 'pytest', testCount: content.split('def test').length - 1,
      reviewReasons: [], needsReview: false, targets: ['somme'] }
  }
  async removeTest(testId: string) { this.tests = this.tests.filter((t) => t.id !== testId) }
  async verifySolution() { return { score: 100 } }
  async exerciseSubmissions() { return [] }
  async reopen() { this.ws.locked = false }
  async live() {
    return {
      exercise: { id: EX_ID, title: this.ws.exercise.title, starterCode: this.ws.starterCode },
      students: [{
        studentId: 's1', studentName: 'Carla Live', studentEmail: 'carla@example.com', code: 'print("en cours")',
        editedAt: new Date().toISOString(), startedAt: null, timeSpentSeconds: 90, locked: false, runsCount: 2,
        lastRunAt: null, lastRunPassed: 1, lastRunTotal: 2, lastRunStatus: 'completed', bestScore: 50, attempts: 1, attemptsAllowed: 2,
      }],
    }
  }
}

export class FakeRunner implements PythonRunner {
  async run(input: { code: string }): Promise<LocalRunResult> {
    const ok = input.code.includes('return a + b')
    return {
      status: 'completed', detail: '', passed: ok ? 1 : 0, total: 1,
      files: [{ name: 'Base', teacherMessage: 'Relisez la consigne', stdout: '', tests: [{ name: 'test_total', outcome: ok ? 'passed' : 'failed', message: ok ? '' : 'assert None == 5' }] }],
    }
  }
}
