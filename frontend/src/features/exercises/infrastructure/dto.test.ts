import { describe, expect, it } from 'vitest'

import { toCatalog, toGraded, toWorkspace } from './dto'

const ex = {
  id: 'e1', title: 'T', short_description: '', instructions: 'I', difficulty: 'medium', student_filename: 'a.py', max_attempts: 3,
  status: 'published', is_active: true, time_limit_minutes: null, hints: [], created_at: null,
}

describe('exercises DTO mapping', () => {
  it('maps a workspace and its state', () => {
    const w = toWorkspace({
      exercise: ex, code: 'x', starter_code: 's', public_tests: [{ id: 't', name: 'B', visibility: 'public', weight: 1, teacher_message: '', content: 'c' }],
      hidden_test_count: 2, attempts_used: 1, attempts_allowed: 3, best_score: 40,
      submissions: [{ id: 's', score: 40, created_at: '2026-01-01T00:00:00Z', status: 'completed', verification: 'server_verified', student_id: 'u', exercise_id: 'e1' }],
      time_spent_seconds: 12, locked: false, submitted_at: null, final_seconds: null, saved_at: null,
    })
    expect(w.exercise.difficulty).toBe('medium')
    expect(w.publicTests[0]?.content).toBe('c')
    expect(w.submissions[0]?.createdAt).toBeInstanceOf(Date)
  })
  it('maps catalog and graded result', () => {
    expect(toCatalog([{ ...ex, best_score: null, attempts_used: 0 }])[0]?.bestScore).toBeNull()
    const g = toGraded({ status: 'completed', score: 50, message: 'm', error: null, hidden: { passed: 1, total: 2 }, hints: [],
      public: [{ name: 'B', teacher_message: 'tm', stdout: '', tests: [{ name: null, outcome: 'passed', message: '' }] }] })
    expect(g.public[0]?.teacherMessage).toBe('tm')
    expect(g.public[0]?.tests[0]?.name).toBe('')
  })
  it('rejects an unknown difficulty', () => {
    expect(() => toCatalog([{ ...ex, difficulty: 'extreme', best_score: null, attempts_used: 0 }])).toThrow()
  })
})
