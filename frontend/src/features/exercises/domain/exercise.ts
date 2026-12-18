/** Domaine Exercises côté client : types et règles d'affichage pures. */

export const DIFFICULTIES = ['easy', 'medium', 'hard'] as const
export type Difficulty = (typeof DIFFICULTIES)[number]
export const EXERCISE_STATUSES = ['draft', 'published', 'archived'] as const
export type ExerciseStatus = (typeof EXERCISE_STATUSES)[number]
export type Visibility = 'public' | 'hidden'

export interface Exercise {
  id: string
  title: string
  shortDescription: string
  instructions: string
  difficulty: Difficulty
  studentFilename: string
  maxAttempts: number
  status: ExerciseStatus
  isActive: boolean
  timeLimitMinutes: number | null
  hints: string[]
}

export interface CatalogEntry extends Exercise {
  bestScore: number | null
  attemptsUsed: number
}

/** Avancement d'un exercice dans la liste (modèle classroom) : à faire, en cours, réussi. */
export type Progress = 'todo' | 'doing' | 'solved'
export const PROGRESS_FILTERS = ['all', 'todo', 'doing', 'solved'] as const
export type ProgressFilter = (typeof PROGRESS_FILTERS)[number]

export function progressOf(e: Pick<CatalogEntry, 'bestScore' | 'attemptsUsed'>): Progress {
  if (e.bestScore !== null && e.bestScore >= 100) return 'solved'
  return e.bestScore !== null || e.attemptsUsed > 0 ? 'doing' : 'todo'
}

export function progressSummary(list: Pick<CatalogEntry, 'bestScore' | 'attemptsUsed'>[]) {
  const counts = { todo: 0, doing: 0, solved: 0 }
  for (const e of list) counts[progressOf(e)] += 1
  return { ...counts, percent: list.length ? Math.round((100 * counts.solved) / list.length) : 0 }
}

export interface ManagedExercise extends Exercise {
  starterCode: string
  solutionCode: string
  authorId: string
  version: number
  canEdit: boolean
}

export interface TestFile {
  id: string
  name: string
  visibility: Visibility
  weight: number
  teacherMessage: string
  content?: string
}

export interface SubmissionSummary {
  id: string
  score: number
  createdAt: Date | null
  status: string
  verification: 'server_verified' | 'client_reported'
  studentId: string
  exerciseId: string
  studentName?: string
  studentEmail?: string
}

export interface WorkspaceState {
  timeSpentSeconds: number
  locked: boolean
  submittedAt: Date | null
  finalSeconds: number | null
  savedAt: Date | null
  /** Départ du chrono du serveur : la limite de temps se compte en temps réel depuis l'ouverture. */
  startedAt: Date | null
}

export interface Workspace extends WorkspaceState {
  exercise: Exercise
  code: string
  starterCode: string
  publicTests: TestFile[]
  hiddenTestCount: number
  attemptsUsed: number
  attemptsAllowed: number
  bestScore: number | null
  submissions: SubmissionSummary[]
}

/** Résultat d'un test individuel (navigateur ou serveur). */
export interface TestOutcome {
  name: string
  outcome: 'passed' | 'failed' | 'error' | string
  message: string
}

export interface PublicFileResult {
  name: string
  teacherMessage: string
  stdout: string
  tests: TestOutcome[]
}

/** Vue étudiante d'une correction serveur (jamais le contenu des tests cachés). */
export interface GradedResult {
  status: string
  score: number | null
  message: string | null
  error: { type: string; message: string; detail: string } | null
  public: PublicFileResult[]
  hidden: { passed: number; total: number } | null
  hints: string[]
}

/** Résultat d'un « Exécuter » dans le navigateur : indicatif, jamais une note. */
export interface LocalRunResult {
  status: 'completed' | 'compile_error' | 'runtime_error' | 'timeout' | 'unavailable'
  detail: string
  files: PublicFileResult[]
  passed: number
  total: number
}

export function attemptsLeft(w: Pick<Workspace, 'attemptsAllowed' | 'attemptsUsed'>): number {
  return Math.max(0, w.attemptsAllowed - w.attemptsUsed)
}

export function canSubmit(w: Workspace): boolean {
  return w.exercise.status === 'published' && w.exercise.isActive && !w.locked && attemptsLeft(w) > 0
}

export function formatDuration(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const sec = s % 60
  const mm = String(m).padStart(2, '0')
  const ss = String(sec).padStart(2, '0')
  return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`
}

/** Temps restant : le serveur compte en temps réel depuis l'ouverture (startedAt), onglet caché ou non. */
export function remainingSeconds(
  w: Pick<Workspace, 'exercise' | 'timeSpentSeconds'> & { startedAt?: Date | null },
  now: number = Date.now(),
): number | null {
  const limit = w.exercise.timeLimitMinutes
  if (!limit) return null
  const used = w.startedAt ? Math.floor((now - w.startedAt.getTime()) / 1000) : w.timeSpentSeconds
  return Math.max(0, limit * 60 - used)
}

/** Score indicatif d'une exécution dans le navigateur (tests visibles seulement). La note officielle est toujours
 * recalculée par le serveur à la soumission, avec les tests cachés : ce score n'est jamais enregistré. */
export function localScore(r: Pick<LocalRunResult, 'status' | 'passed' | 'total'>): number | null {
  if (r.status !== 'completed' || r.total <= 0) return null
  return Math.round((100 * r.passed) / r.total)
}

export function scoreTone(score: number | null): 'success' | 'warning' | 'danger' | 'none' {
  if (score === null) return 'none'
  if (score >= 100) return 'success'
  return score >= 60 ? 'warning' : 'danger'
}

/** Fiche générée automatiquement à partir d'un fichier de test (déduite, sans IA). */
export interface GeneratedFiche {
  title: string
  description: string
  instructions: string
  starterCode: string
  studentFilename: string
  testFormat: string | null
  testCount: number
  reviewReasons: string[]
  needsReview: boolean
  targets: string[]
}
