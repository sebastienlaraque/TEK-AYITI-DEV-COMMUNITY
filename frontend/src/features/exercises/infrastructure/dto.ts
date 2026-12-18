import { z } from 'zod'

import { DIFFICULTIES, EXERCISE_STATUSES, type CatalogEntry, type Exercise, type GradedResult, type ManagedExercise, type SubmissionSummary, type TestFile, type Workspace, type WorkspaceState } from '../domain/exercise'

const date = z.string().nullable().transform((v) => (v ? new Date(v) : null))

const exerciseSchema = z.object({
  id: z.string(), title: z.string(), short_description: z.string(), instructions: z.string(),
  difficulty: z.enum(DIFFICULTIES), student_filename: z.string(), max_attempts: z.number(), status: z.enum(EXERCISE_STATUSES),
  is_active: z.boolean(), time_limit_minutes: z.number().nullable(), hints: z.array(z.string()),
})
const testSchema = z.object({
  id: z.string(), name: z.string(), visibility: z.enum(['public', 'hidden']), weight: z.number(),
  teacher_message: z.string(), content: z.string().optional(),
})
const submissionSchema = z.object({
  id: z.string(), score: z.number(), created_at: date, status: z.string(),
  verification: z.enum(['server_verified', 'client_reported']), student_id: z.string(), exercise_id: z.string(),
  student_name: z.string().optional(), student_email: z.string().optional(),
})
const stateSchema = z.object({
  time_spent_seconds: z.number(), locked: z.boolean(), submitted_at: date, final_seconds: z.number().nullable(), saved_at: date, started_at: date.optional(),
})
const testOutcome = z.object({ name: z.string().nullable().transform((v) => v ?? ''), outcome: z.string(), message: z.string().default('') })
export const gradedSchema = z.object({
  status: z.string(), score: z.number().nullable(), message: z.string().nullable(),
  error: z.object({ type: z.string(), message: z.string(), detail: z.string() }).nullable(),
  public: z.array(z.object({ name: z.string(), teacher_message: z.string(), stdout: z.string(), tests: z.array(testOutcome) })),
  hidden: z.object({ passed: z.number(), total: z.number() }).nullable(),
  hints: z.array(z.string()),
})

const toExercise = (d: z.infer<typeof exerciseSchema>): Exercise => ({
  id: d.id, title: d.title, shortDescription: d.short_description, instructions: d.instructions, difficulty: d.difficulty,
  studentFilename: d.student_filename, maxAttempts: d.max_attempts, status: d.status, isActive: d.is_active,
  timeLimitMinutes: d.time_limit_minutes, hints: d.hints,
})
export const toTest = (raw: unknown): TestFile => {
  const d = testSchema.parse(raw)
  return { id: d.id, name: d.name, visibility: d.visibility, weight: d.weight, teacherMessage: d.teacher_message, ...(d.content !== undefined && { content: d.content }) }
}
export const toSubmission = (raw: unknown): SubmissionSummary => {
  const d = submissionSchema.parse(raw)
  return { id: d.id, score: d.score, createdAt: d.created_at, status: d.status, verification: d.verification, studentId: d.student_id, exerciseId: d.exercise_id,
    ...(d.student_name && { studentName: d.student_name }), ...(d.student_email && { studentEmail: d.student_email }) }
}
export const toState = (raw: unknown): WorkspaceState => {
  const d = stateSchema.parse(raw)
  return { timeSpentSeconds: d.time_spent_seconds, locked: d.locked, submittedAt: d.submitted_at, finalSeconds: d.final_seconds, savedAt: d.saved_at, startedAt: d.started_at ?? null }
}
export const toCatalog = (raw: unknown): CatalogEntry[] =>
  z.array(exerciseSchema.extend({ best_score: z.number().nullable(), attempts_used: z.number() })).parse(raw)
    .map((d) => ({ ...toExercise(d), bestScore: d.best_score, attemptsUsed: d.attempts_used }))

export const toManaged = (raw: unknown): ManagedExercise => {
  const d = exerciseSchema.extend({ starter_code: z.string(), solution_code: z.string(), author_id: z.string(), version: z.number(), can_edit: z.boolean() }).parse(raw)
  return { ...toExercise(d), starterCode: d.starter_code, solutionCode: d.solution_code, authorId: d.author_id, version: d.version, canEdit: d.can_edit }
}

export const toGraded = (raw: unknown): GradedResult => {
  const d = gradedSchema.parse(raw)
  return { ...d, public: d.public.map((f) => ({ name: f.name, teacherMessage: f.teacher_message, stdout: f.stdout, tests: f.tests })) }
}

export const toWorkspace = (raw: unknown): Workspace => {
  const d = z.object({
    exercise: exerciseSchema, code: z.string(), starter_code: z.string(), public_tests: z.array(z.unknown()),
    hidden_test_count: z.number(), attempts_used: z.number(), attempts_allowed: z.number(), best_score: z.number().nullable(),
    submissions: z.array(z.unknown()),
  }).passthrough().parse(raw)
  return {
    ...toState(raw), exercise: toExercise(d.exercise), code: d.code, starterCode: d.starter_code,
    publicTests: d.public_tests.map(toTest), hiddenTestCount: d.hidden_test_count, attemptsUsed: d.attempts_used,
    attemptsAllowed: d.attempts_allowed, bestScore: d.best_score, submissions: d.submissions.map(toSubmission),
  }
}
