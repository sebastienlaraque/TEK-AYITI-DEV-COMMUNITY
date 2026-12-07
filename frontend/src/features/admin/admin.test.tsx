import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { keepForImport } from '@/features/admin/domain/admin'
import { FakeExercisesRepository } from '@/test/fake-exercises'
import { featureDeps, fakeAdmin } from '@/test/fake-features'
import { FakeIdentityRepository, makeUser } from '@/test/fake-identity'
import { renderApp } from '@/test/render'

const admin = makeUser({ id: 'a1', role: 'admin', fullName: 'Admin Root' })

describe('administration', () => {
  it('filters files before an import', () => {
    expect(keepForImport('Cours/Ex1/test_a.py', 100)).toBe(true)
    expect(keepForImport('Cours/__pycache__/x.py', 100)).toBe(false)
    expect(keepForImport('Cours/image.png', 100)).toBe(false)
    expect(keepForImport('Cours/big.py', 400 * 1024)).toBe(false)
  })

  it('shows the dashboard with alerts and statistics', async () => {
    renderApp('/admin', new FakeIdentityRepository(admin), undefined, featureDeps())
    expect(await screen.findByText('1 signalement(s) à traiter')).toBeInTheDocument()
    expect(screen.getByText('1 inscription(s) en attente de validation')).toBeInTheDocument()
    expect(screen.getByText('72.5 %')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /admin django/i })).toHaveAttribute('href', '/django-admin/')
  })

  it('moderates a report', async () => {
    const repo = fakeAdmin()
    const resolve = vi.spyOn(repo, 'resolve')
    renderApp('/moderation', new FakeIdentityRepository(admin), undefined, featureDeps({ admin: repo }))
    expect(await screen.findByText('Achetez maintenant')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Masquer' }))
    await waitFor(() => expect(resolve).toHaveBeenCalledWith('r1', 'hide', ''))
  })

  it('toggles registration approval and reads the audit log', async () => {
    const { unmount } = renderApp('/admin/reglages', new FakeIdentityRepository(admin), undefined, featureDeps())
    const box = await screen.findByRole('checkbox', { name: /valider les nouvelles inscriptions/i })
    await userEvent.click(box)
    expect(await screen.findByText('Modifications enregistrées.')).toBeInTheDocument()
    unmount()
    renderApp('/admin/journal', new FakeIdentityRepository(admin), undefined, featureDeps())
    expect(await screen.findByText('ana -> mentor')).toBeInTheDocument()
  })

  it('imports a folder: preview, choices, creation', async () => {
    const repo = fakeAdmin()
    const apply = vi.spyOn(repo, 'apply')
    renderApp('/gestion/import', new FakeIdentityRepository(makeUser({ role: 'mentor' })), undefined, featureDeps({ admin: repo }))
    const zip = new File(['PK'], 'cours.zip', { type: 'application/zip' })
    await userEvent.upload(await screen.findByLabelText(/choisir un \.zip/i), zip)
    const title = await screen.findByDisplayValue('Calcul')
    await userEvent.clear(title)
    await userEvent.type(title, 'Calcul renommé')
    await userEvent.click(screen.getByRole('button', { name: 'Créer 1 exercice(s)' }))
    expect(await screen.findByText('1 exercice(s) créé(s).')).toBeInTheDocument()
    expect(apply.mock.calls[0]![1]).toEqual({ 'a#calc': { include: true, title: 'Calcul renommé', difficulty: 'easy', maxAttempts: 3 } })
  })

  it('generates an editable sheet from a test file and creates the exercise with it', async () => {
    const exercises = new FakeExercisesRepository()
    const { router } = renderApp('/gestion/import', new FakeIdentityRepository(makeUser({ role: 'mentor' })), exercises, featureDeps())
    await userEvent.type(await screen.findByLabelText('Contenu (pytest ou unittest)'), 'from m import addition')
    await userEvent.click(screen.getByRole('button', { name: 'Générer' }))
    expect(await screen.findByDisplayValue('Additionner deux nombres')).toBeInTheDocument()
    expect(screen.getByText('Généré par IA')).toBeInTheDocument()
    expect(screen.getByText('« addition » à vérifier')).toBeInTheDocument()
    const title = screen.getByDisplayValue('Additionner deux nombres')
    await userEvent.clear(title)
    await userEvent.type(title, 'Addition relue')
    await userEvent.click(screen.getByRole('button', { name: /créer l’exercice/i }))
    await waitFor(() => expect(router.state.location.pathname).toMatch(/^\/gestion\/exercices\//))
    expect(exercises.managed[0]).toMatchObject({ title: 'Addition relue', studentFilename: 'm.py', hints: ['Pense à l’opérateur +.', 'Renvoie le résultat.'] })
  })

  it('fills an imported exercise from the AI sheet before creation', async () => {
    const repo = fakeAdmin()
    const apply = vi.spyOn(repo, 'apply')
    renderApp('/gestion/import', new FakeIdentityRepository(makeUser({ role: 'mentor' })), undefined, featureDeps({ admin: repo }))
    await userEvent.upload(await screen.findByLabelText(/choisir un \.zip/i), new File(['PK'], 'c.zip', { type: 'application/zip' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Fiche IA' }))
    expect(await screen.findAllByDisplayValue('Additionner deux nombres')).toHaveLength(2) // ligne d'import + fiche
    await userEvent.click(screen.getByRole('button', { name: 'Créer 1 exercice(s)' }))
    await waitFor(() => expect(apply).toHaveBeenCalled())
    expect(apply.mock.calls[0]![1]['a#calc']!.instructions).not.toContain('Sorties attendues') // aucune sortie : pas de section
    expect(apply.mock.calls[0]![1]['a#calc']).toMatchObject({
      title: 'Additionner deux nombres', instructions: '1. Crée m.py.\n2. Écris addition(a, b).', hints: ['Pense à l’opérateur +.', 'Renvoie le résultat.'],
    })
  })
})

describe('expected outputs', () => {
  it('are appended to the editable instructions', async () => {
    const { instructionsWithExamples } = await import('@/features/admin/domain/admin')
    const text = instructionsWithExamples({ title: 'T', description: '', instructions: ['Écris f.'], difficulty: 'BEGINNER',
      hints: [], missing: [], expectedOutputs: ['f(2) → 4'] }, 'Sorties attendues')
    expect(text).toBe('1. Écris f.\n\nSorties attendues :\n- f(2) → 4')
  })
})
