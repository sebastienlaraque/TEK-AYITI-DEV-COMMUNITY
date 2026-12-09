import type {
  CatalogEntry,
  Difficulty,
  ExerciseStatus,
  GeneratedFiche,
  GradedResult,
  LocalRunResult,
  ManagedExercise,
  SubmissionSummary,
  TestFile,
  Visibility,
  Workspace,
  WorkspaceState,
} from '../domain/exercise'

export interface ExerciseInput {
  title: string
  studentFilename: string
  shortDescription?: string
  instructions?: string
  difficulty?: Difficulty
  starterCode?: string
  solutionCode?: string
  maxAttempts?: number
  timeLimitMinutes?: number | null
  hints?: string[]
}

export interface TestFileInput {
  name: string
  content: string
  visibility?: Visibility
  weight?: number
  teacherMessage?: string
}

export interface SubmitOutcome {
  submission: SubmissionSummary
  result: GradedResult
  attemptsUsed: number
  attemptsAllowed: number
  locked: boolean
}

export interface SubmissionDetail extends SubmissionSummary {
  code: string
  result: GradedResult | Record<string, unknown>
}

export interface ExercisesRepository {
  catalog(search?: string): Promise<CatalogEntry[]>
  workspace(exerciseId: string): Promise<Workspace>
  saveDraft(exerciseId: string, code: string): Promise<WorkspaceState>
  trackTime(exerciseId: string, seconds: number): Promise<WorkspaceState>
  recordRun(exerciseId: string, passed: number, total: number, status: string): Promise<void>
  submit(exerciseId: string, code: string, final: boolean): Promise<SubmitOutcome>
  submission(id: string): Promise<SubmissionDetail>
  // gestion (professeur / admin)
  listManaged(mine: boolean): Promise<ManagedExercise[]>
  getManaged(id: string): Promise<{ exercise: ManagedExercise; tests: TestFile[] }>
  create(input: ExerciseInput): Promise<ManagedExercise>
  update(id: string, version: number, input: Partial<ExerciseInput>): Promise<ManagedExercise>
  setStatus(id: string, status: ExerciseStatus): Promise<ManagedExercise>
  setActive(id: string, active: boolean): Promise<ManagedExercise>
  remove(id: string): Promise<void>
  removeAll(): Promise<void>
  addTest(exerciseId: string, input: TestFileInput): Promise<TestFile>
  generateFiche(content: string, path: string, hidden: boolean): Promise<GeneratedFiche>
  updateTest(testId: string, input: Partial<TestFileInput>): Promise<TestFile>
  removeTest(testId: string): Promise<void>
  verifySolution(id: string): Promise<{ score: number }>
  exerciseSubmissions(id: string): Promise<SubmissionSummary[]>
  reopen(exerciseId: string, studentId: string): Promise<void>
  live(exerciseId: string): Promise<LiveView>
}

export interface LiveStudent {
  studentId: string
  studentName: string
  studentEmail: string
  code: string
  editedAt: string | null
  startedAt: string | null
  timeSpentSeconds: number
  locked: boolean
  runsCount: number
  lastRunAt: string | null
  lastRunPassed: number | null
  lastRunTotal: number | null
  lastRunStatus: string
  bestScore: number | null
  attempts: number
  attemptsAllowed: number
}

export interface LiveView {
  exercise: { id: string; title: string; starterCode: string }
  students: LiveStudent[]
}

/** Exécute du Python côté navigateur (Pyodide). Indicatif : ne remplace jamais la correction serveur. */
export interface PythonRunner {
  warmUp?(): void
  run(input: { filename: string; code: string; tests: { name: string; content: string; teacherMessage: string }[] }): Promise<LocalRunResult>
}
