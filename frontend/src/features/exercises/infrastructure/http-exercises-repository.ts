import { camelize } from '@/shared/lib/camelize'
import { http } from '@/shared/lib/http'

import type { ExerciseInput, ExercisesRepository, TestFileInput } from '../application/ports'
import { toCatalog, toGraded, toManaged, toState, toSubmission, toTest, toWorkspace } from './dto'

function exerciseBody(i: Partial<ExerciseInput>) {
  const map: Record<string, unknown> = {
    title: i.title, student_filename: i.studentFilename, short_description: i.shortDescription, instructions: i.instructions,
    difficulty: i.difficulty, starter_code: i.starterCode, solution_code: i.solutionCode, max_attempts: i.maxAttempts,
    time_limit_minutes: i.timeLimitMinutes, hints: i.hints,
  }
  return Object.fromEntries(Object.entries(map).filter(([, v]) => v !== undefined))
}

function testBody(i: Partial<TestFileInput>) {
  const map: Record<string, unknown> = { name: i.name, content: i.content, visibility: i.visibility, weight: i.weight, teacher_message: i.teacherMessage }
  return Object.fromEntries(Object.entries(map).filter(([, v]) => v !== undefined))
}

export const httpExercisesRepository: ExercisesRepository = {
  catalog: async (search) => toCatalog(await http.get(`/exercises/${search ? `?search=${encodeURIComponent(search)}` : ''}`)),
  workspace: async (id) => toWorkspace(await http.get(`/exercises/${id}/workspace/`)),
  saveDraft: async (id, code) => toState(await http.request(`/exercises/${id}/draft/`, 'PUT', { code })),
  trackTime: async (id, seconds) => toState(await http.post(`/exercises/${id}/time/`, { seconds })),
  recordRun: async (id, passed, total, status) => {
    await http.post(`/exercises/${id}/runs/`, { passed, total, status })
  },
  submit: async (id, code, final) => {
    const r = await http.post<Record<string, unknown>>(`/exercises/${id}/submit/`, { code, final })
    return {
      submission: toSubmission(r.submission), result: toGraded(r.result), attemptsUsed: Number(r.attempts_used),
      attemptsAllowed: Number(r.attempts_allowed), locked: Boolean(r.locked),
    }
  },
  submission: async (id) => {
    const r = await http.get<Record<string, unknown>>(`/submissions/${id}/`)
    const isStudentView = typeof r.result === 'object' && r.result !== null && 'public' in r.result
    return { ...toSubmission(r), code: String(r.code), result: isStudentView ? toGraded(r.result) : (r.result as Record<string, unknown>) }
  },
  listManaged: async (mine) => ((await http.get<unknown[]>(`/manage/exercises/${mine ? '?mine=1' : ''}`)) ?? []).map(toManaged),
  getManaged: async (id) => {
    const r = await http.get<Record<string, unknown>>(`/manage/exercises/${id}/`)
    return { exercise: toManaged(r), tests: ((r.tests as unknown[]) ?? []).map(toTest) }
  },
  create: async (input) => toManaged(await http.post('/manage/exercises/', exerciseBody(input))),
  update: async (id, version, input) => toManaged(await http.patch(`/manage/exercises/${id}/`, { ...exerciseBody(input), version })),
  setStatus: async (id, status) => toManaged(await http.post(`/manage/exercises/${id}/status/`, { status })),
  setActive: async (id, active) => toManaged(await http.post(`/manage/exercises/${id}/active/`, { is_active: active })),
  remove: (id) => http.request(`/manage/exercises/${id}/`, 'DELETE'),
  removeAll: () => http.request('/manage/exercises/', 'DELETE'),
  addTest: async (id, input) => toTest(await http.post(`/manage/exercises/${id}/tests/`, testBody(input))),
  generateFiche: async (content, path, hidden) => camelize(await http.post('/manage/generate/', { content, path, hidden })),
  updateTest: async (testId, input) => toTest(await http.patch(`/manage/tests/${testId}/`, testBody(input))),
  removeTest: (testId) => http.request(`/manage/tests/${testId}/`, 'DELETE'),
  verifySolution: async (id) => {
    const r = await http.post<{ score: number }>(`/manage/exercises/${id}/verify/`)
    return { score: r.score }
  },
  exerciseSubmissions: async (id) => (await http.get<unknown[]>(`/manage/exercises/${id}/submissions/`)).map(toSubmission),
  reopen: async (exerciseId, studentId) => {
    await http.post(`/manage/exercises/${exerciseId}/students/${studentId}/reopen/`)
  },
  live: async (id) => camelize(await http.get(`/manage/exercises/${id}/live/`)),
}
