import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { buildTree, folderPath, isOnline } from '@/features/learning/domain/learning'
import { FakeExercisesRepository } from '@/test/fake-exercises'
import { featureDeps, fakeLearning } from '@/test/fake-features'
import { FakeIdentityRepository, makeUser } from '@/test/fake-identity'
import { renderApp } from '@/test/render'

const mentor = makeUser({ id: 'm1', role: 'mentor', fullName: 'Prof Demo' })

describe('learning domain', () => {
  it('builds the folder tree and paths', async () => {
    const tree = await fakeLearning().tree()
    const { roots, loose } = buildTree(tree)
    expect(roots).toHaveLength(1)
    expect(roots[0]!.children[0]!.folder.name).toBe('Chapitre 1')
    expect(roots[0]!.exercises.map((e) => e.title)).toEqual(['Moyenne'])
    expect(loose).toEqual([])
    expect(folderPath(tree.folders, 'f2')).toBe('Python 1 › Chapitre 1')
  })

  it('detects online users (5 minutes)', () => {
    const now = Date.parse('2026-01-01T10:00:00Z')
    expect(isOnline('2026-01-01T09:57:00Z', now)).toBe(true)
    expect(isOnline('2026-01-01T09:50:00Z', now)).toBe(false)
    expect(isOnline(null, now)).toBe(false)
  })
})

describe('learning pages', () => {
  it('shows paths with progress to a student', async () => {
    renderApp('/parcours', new FakeIdentityRepository(makeUser()), undefined, featureDeps())
    expect(await screen.findByRole('heading', { name: 'Parcours' })).toBeInTheDocument()
    expect(screen.getByText('Python 1')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Somme' })).toHaveAttribute('href', '/exercices/e1')
    expect(screen.queryByRole('button', { name: /créer le dossier/i })).not.toBeInTheDocument()
  })

  it('lets a teacher create a folder and move an exercise', async () => {
    const repo = fakeLearning()
    const create = vi.spyOn(repo, 'createFolder')
    const place = vi.spyOn(repo, 'placeExercise')
    renderApp('/parcours', new FakeIdentityRepository(mentor), undefined, featureDeps({ learning: repo }))
    await userEvent.type(await screen.findByLabelText('Nom du dossier'), '  Chapitre 2 ')
    await userEvent.click(screen.getByRole('button', { name: /créer le dossier/i }))
    await waitFor(() => expect(create).toHaveBeenCalledWith('Chapitre 2', null))
    await userEvent.selectOptions(screen.getByLabelText('Dossier de l’exercice « Somme »'), 'f1')
    await waitFor(() => expect(place).toHaveBeenCalledWith('e1', 'f1'))
  })

  it('shows my progress and the leaderboard', async () => {
    const { unmount } = renderApp('/progression', new FakeIdentityRepository(makeUser()), undefined, featureDeps())
    expect(await screen.findByRole('progressbar', { name: 'Progression' })).toHaveAttribute('aria-valuenow', '50')
    expect(screen.getByText('1 / 2')).toBeInTheDocument()
    unmount()
    renderApp('/palmares', new FakeIdentityRepository(makeUser()), undefined, featureDeps())
    const me = await screen.findByRole('row', { current: true })
    expect(within(me).getByText('Ana Pierre')).toBeInTheDocument()
  })

  it('shows student tracking, detail and teachers', async () => {
    const admin = makeUser({ id: 'a1', role: 'admin' })
    const { unmount } = renderApp('/suivi', new FakeIdentityRepository(mentor), undefined, featureDeps())
    expect(await screen.findByRole('link', { name: /bob top/i })).toHaveAttribute('href', '/suivi/etudiants/s1')
    unmount()
    const r2 = renderApp('/suivi/etudiants/s1', new FakeIdentityRepository(mentor), undefined, featureDeps())
    expect(await screen.findByRole('heading', { name: 'Bob Top' })).toBeInTheDocument()
    r2.unmount()
    renderApp('/admin/professeurs', new FakeIdentityRepository(admin), undefined, featureDeps())
    expect(await screen.findByText('Prof Demo')).toBeInTheDocument()
    expect(screen.getByText('80 %')).toBeInTheDocument()
  })

  it('shows the live view to a teacher', async () => {
    renderApp('/gestion/exercices/x/direct', new FakeIdentityRepository(mentor), new FakeExercisesRepository(), featureDeps())
    expect(await screen.findByRole('heading', { name: 'Suivi en direct' })).toBeInTheDocument()
    expect(screen.getByLabelText('Code en cours de l’étudiant')).toHaveTextContent('print("en cours")')
    expect(screen.getByText('Dernier essai : 1/2')).toBeInTheDocument()
  })
})
