import { describe, expect, it } from 'vitest'

import { makeWorkspace } from '@/test/fake-exercises'

import { attemptsLeft, canSubmit, formatDuration, localScore, remainingSeconds, scoreTone } from './exercise'

describe('exercise domain', () => {
  it('counts remaining attempts and submission rights', () => {
    expect(attemptsLeft(makeWorkspace({ attemptsUsed: 1 }))).toBe(1)
    expect(canSubmit(makeWorkspace())).toBe(true)
    expect(canSubmit(makeWorkspace({ locked: true }))).toBe(false)
    expect(canSubmit(makeWorkspace({ attemptsUsed: 2 }))).toBe(false)
    const w = makeWorkspace()
    expect(canSubmit({ ...w, exercise: { ...w.exercise, isActive: false } })).toBe(false)
    expect(canSubmit({ ...w, exercise: { ...w.exercise, status: 'archived' } })).toBe(false)
  })
  it('formats durations', () => {
    expect(formatDuration(65)).toBe('01:05')
    expect(formatDuration(3725)).toBe('1:02:05')
    expect(formatDuration(-3)).toBe('00:00')
  })
  it('computes remaining time only with a limit', () => {
    const w = makeWorkspace()
    expect(remainingSeconds(w)).toBeNull()
    expect(remainingSeconds({ exercise: { ...w.exercise, timeLimitMinutes: 2 }, timeSpentSeconds: 30 })).toBe(90)
  })
  it('counts the time limit on the wall clock from the server start', () => {
    const w = makeWorkspace()
    const startedAt = new Date('2026-01-01T10:00:00Z')
    const limited = { exercise: { ...w.exercise, timeLimitMinutes: 5 }, timeSpentSeconds: 10, startedAt }
    expect(remainingSeconds(limited, startedAt.getTime() + 60_000)).toBe(240)
    expect(remainingSeconds(limited, startedAt.getTime() + 3_600_000)).toBe(0)
  })
  it('picks a score tone', () => {
    expect([scoreTone(null), scoreTone(100), scoreTone(70), scoreTone(10)]).toEqual(['none', 'success', 'warning', 'danger'])
  })
  it('computes an indicative local score from visible tests only', () => {
    expect(localScore({ status: 'completed', passed: 2, total: 3 })).toBe(67)
    expect(localScore({ status: 'completed', passed: 0, total: 0 })).toBeNull()
    expect(localScore({ status: 'timeout', passed: 0, total: 2 })).toBeNull()
  })
})
