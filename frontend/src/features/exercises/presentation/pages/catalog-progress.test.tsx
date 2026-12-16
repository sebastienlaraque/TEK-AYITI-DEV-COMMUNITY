import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { progressOf, progressSummary } from '@/features/exercises/domain/exercise'
import { FakeExercisesRepository } from '@/test/fake-exercises'
import { featureDeps } from '@/test/fake-features'
import { FakeIdentityRepository, makeUser } from '@/test/fake-identity'
import { renderApp } from '@/test/render'

describe('exercise progress (classroom model)', () => {
  it('classifies exercises as to do, in progress or solved', () => {
    expect(progressOf({ bestScore: null, attemptsUsed: 0 })).toBe('todo')
    expect(progressOf({ bestScore: 40, attemptsUsed: 1 })).toBe('doing')
    expect(progressOf({ bestScore: 100, attemptsUsed: 2 })).toBe('solved')
    expect(progressSummary([{ bestScore: 100, attemptsUsed: 1 }, { bestScore: null, attemptsUsed: 0 }])).toEqual({ todo: 1, doing: 0, solved: 1, percent: 50 })
  })

  it('filters the student list and shows overall progress', async () => {
    const exercises = new FakeExercisesRepository()
    renderApp('/exercices', new FakeIdentityRepository(makeUser()), exercises, featureDeps())
    const bar = await screen.findByRole('progressbar', { name: 'Progression globale' })
    expect(bar).toHaveAttribute('aria-valuenow')
    const filters = screen.getByRole('group')
    await userEvent.click(within(filters).getByRole('button', { name: 'Réussis' }))
    expect(within(filters).getByRole('button', { name: 'Réussis' })).toHaveAttribute('aria-pressed', 'true')
  })
})
