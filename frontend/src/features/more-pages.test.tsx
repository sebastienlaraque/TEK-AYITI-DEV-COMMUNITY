import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { EX_ID, FakeExercisesRepository } from '@/test/fake-exercises'
import { featureDeps } from '@/test/fake-features'
import { FakeIdentityRepository, makeUser, PASSWORD } from '@/test/fake-identity'
import { renderApp } from '@/test/render'

const mentor = makeUser({ id: 'm1', role: 'mentor' })

describe('other pages', () => {
  it('requests and confirms a password reset', async () => {
    const repo = new FakeIdentityRepository()
    const { unmount } = renderApp('/mot-de-passe-oublie', repo, undefined, featureDeps())
    await userEvent.type(await screen.findByLabelText(/adresse e-mail/i), 'Ana@Example.com')
    await userEvent.click(screen.getByRole('button', { name: /envoyer le lien/i }))
    expect(await screen.findByRole('status')).toHaveTextContent(/vient d’être envoyé/i)
    expect(repo.calls).toContain('reset:ana@example.com')
    unmount()
    renderApp('/reinitialiser-mot-de-passe?uid=u&token=t', repo, undefined, featureDeps())
    await userEvent.type(await screen.findByLabelText(/nouveau mot de passe/i), PASSWORD)
    await userEvent.click(screen.getByRole('button', { name: /changer le mot de passe/i }))
    expect(await screen.findByText(/mot de passe modifié/i)).toBeInTheDocument()
  })

  it('reports an incomplete reset link', async () => {
    renderApp('/reinitialiser-mot-de-passe', new FakeIdentityRepository(), undefined, featureDeps())
    expect(await screen.findByText(/lien incomplet/i)).toBeInTheDocument()
  })

  it('lists managed exercises and the submissions of one exercise', async () => {
    const exercises = new FakeExercisesRepository()
    await exercises.create({ title: 'Moyenne', studentFilename: 'moy.py' })
    const { unmount } = renderApp('/gestion/exercices', new FakeIdentityRepository(mentor), exercises, featureDeps())
    expect(await screen.findByText('Moyenne')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'En direct' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('checkbox'))
    unmount()
    renderApp(`/gestion/exercices/${EX_ID}/soumissions`, new FakeIdentityRepository(mentor), exercises, featureDeps())
    expect(await screen.findByRole('heading')).toBeInTheDocument()
  })

  it('shows a submission to its student', async () => {
    const exercises = new FakeExercisesRepository()
    await exercises.submit(EX_ID, 'return a + b', false)
    renderApp('/soumissions/s1', new FakeIdentityRepository(makeUser()), exercises, featureDeps())
    await waitFor(() => expect(screen.getByText('x')).toBeInTheDocument())
  })

  it('switches theme and language', async () => {
    renderApp('/', new FakeIdentityRepository(), undefined, featureDeps())
    await userEvent.selectOptions((await screen.findAllByLabelText('Langue'))[0]!, 'en')
    expect(await screen.findByRole('heading', { name: /learn to code/i })).toBeInTheDocument()
    await userEvent.click(screen.getAllByRole('button', { name: /theme/i })[0]!)
    expect(document.documentElement.classList.contains('dark')).toBe(true)
    await userEvent.selectOptions(screen.getAllByLabelText('Language')[0]!, 'fr')
  })
})

describe('sensitive actions are confirmed', () => {
  it('admin deletes a user after confirming in the dialog', async () => {
    const admin = makeUser({ id: 'a1', role: 'admin', fullName: 'Admin Root', email: 'root@x.co' })
    const target = makeUser({ id: 'u2', fullName: 'Élève Parti', email: 'eleve@x.co' })
    const repo = new FakeIdentityRepository(admin, [admin, target])
    renderApp('/admin/utilisateurs', repo, undefined, featureDeps())
    expect(screen.queryByRole('button', { name: 'Supprimer Admin Root' })).toBeNull()
    await userEvent.click(await screen.findByRole('button', { name: 'Supprimer Élève Parti' }))
    const dialog = await screen.findByRole('alertdialog')
    expect(dialog).toHaveTextContent(/anonymisé/)
    await userEvent.click(screen.getByRole('button', { name: 'Annuler' }))
    expect(repo.users).toHaveLength(2)
    await userEvent.click(screen.getByRole('button', { name: 'Supprimer Élève Parti' }))
    await userEvent.click(within(await screen.findByRole('alertdialog')).getByRole('button', { name: 'Supprimer' }))
    await waitFor(() => expect(repo.users.map((u) => u.id)).toEqual(['a1']))
  })

  it('teacher closes, reopens and soft-deletes an exercise from the list', async () => {
    const exercises = new FakeExercisesRepository()
    const ex = await exercises.create({ title: 'Moyenne', studentFilename: 'moy.py' })
    renderApp('/gestion/exercices', new FakeIdentityRepository(mentor), exercises, featureDeps())
    expect(await screen.findByText('Ouvert')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Fermer' }))
    await userEvent.click(within(await screen.findByRole('alertdialog')).getByRole('button', { name: 'Fermer' }))
    expect(await screen.findByText('Fermé')).toBeInTheDocument()
    expect(exercises.managed[0]!.isActive).toBe(false)
    await userEvent.click(screen.getByRole('button', { name: 'Rouvrir' }))
    await userEvent.click(within(await screen.findByRole('alertdialog')).getByRole('button', { name: 'Rouvrir' }))
    await waitFor(() => expect(exercises.managed[0]!.isActive).toBe(true))
    await userEvent.click(screen.getByRole('button', { name: `Supprimer « ${ex.title} »` }))
    await userEvent.click(within(await screen.findByRole('alertdialog')).getByRole('button', { name: 'Supprimer' }))
    await waitFor(() => expect(exercises.managed).toHaveLength(0))
  })
})
