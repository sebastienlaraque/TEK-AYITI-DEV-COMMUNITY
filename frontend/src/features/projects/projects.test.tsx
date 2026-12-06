import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { safeUrl } from '@/features/projects/domain/project'
import { FakeProjects, featureDeps } from '@/test/fake-features'
import { FakeIdentityRepository, makeUser } from '@/test/fake-identity'
import { renderApp } from '@/test/render'

describe('projects', () => {
  it('only keeps http(s) links', () => {
    expect(safeUrl('https://github.com/a')).toBe('https://github.com/a')
    expect(safeUrl('javascript:alert(1)')).toBeNull()
    expect(safeUrl('pas une url')).toBeNull()
  })

  it('shows a project, its safe links, stars and feedback', async () => {
    const projects = new FakeProjects()
    renderApp('/projets/p1', new FakeIdentityRepository(makeUser({ id: 'other' })), undefined, featureDeps({ projects }))
    expect(await screen.findByRole('heading', { name: 'Gestion de notes' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /code source/i })).toHaveAttribute('rel', expect.stringContaining('noopener'))
    expect(screen.queryByRole('link', { name: /démo/i })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { pressed: false }))
    await waitFor(() => expect(projects.p.starred).toBe(true))
    await userEvent.type(screen.getByLabelText('Votre retour'), 'Bravo !')
    await userEvent.click(screen.getAllByRole('button', { name: 'Envoyer' }).at(-1)!)
    expect(await screen.findByText('Bravo !')).toBeInTheDocument()
  })

  it('creates a project', async () => {
    const projects = new FakeProjects()
    const { router } = renderApp('/projets/nouveau', new FakeIdentityRepository(makeUser()), undefined, featureDeps({ projects }))
    await userEvent.type(await screen.findByLabelText('Titre'), 'Mon jeu')
    await userEvent.type(screen.getByLabelText('Résumé'), 'Un petit jeu en Python.')
    await userEvent.click(screen.getByRole('button', { name: 'Enregistrer' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/projets/p2'))
  })

  it('lists projects', async () => {
    renderApp('/projets', new FakeIdentityRepository(makeUser()), undefined, featureDeps())
    expect(await screen.findByRole('link', { name: 'Gestion de notes' })).toHaveAttribute('href', '/projets/p1')
  })
})
