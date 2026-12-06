import { describe, expect, it } from 'vitest'

import { makeWorkspace } from '@/test/fake-exercises'

import { attemptsLeft, canSubmit, formatDuration, remainingSeconds, scoreTone } from './exercise'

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
  it('picks a score tone', () => {
    expect([scoreTone(null), scoreTone(100), scoreTone(70), scoreTone(10)]).toEqual(['none', 'success', 'warning', 'danger'])
  })
})
