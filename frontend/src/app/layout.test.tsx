import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { featureDeps } from '@/test/fake-features'
import { FakeIdentityRepository, makeUser } from '@/test/fake-identity'
import { renderApp } from '@/test/render'

/** Barre latérale sur le modèle de l'app classroom : entrées principales puis « Plus ». */
describe('sidebar', () => {
  it('gives a student Home, Exercises and Messages, and community features under More', async () => {
    renderApp('/tableau-de-bord', new FakeIdentityRepository(makeUser({ role: 'student' })), undefined, featureDeps())
    const nav = (await screen.findAllByRole('link', { name: 'Accueil' }))[0]!.closest('nav')!
    expect(within(nav).getByRole('link', { name: 'Accueil' })).toHaveAttribute('href', '/tableau-de-bord')
    expect(within(nav).getByRole('link', { name: 'Exercices' })).toHaveAttribute('href', '/exercices')
    expect(within(nav).getByRole('link', { name: 'Messages' })).toHaveAttribute('href', '/messages')
    expect(within(nav).queryByRole('link', { name: 'Mes étudiants' })).not.toBeInTheDocument()
    expect(screen.getAllByText('Plus').length).toBeGreaterThan(0)
    expect(screen.getAllByRole('link', { name: 'Communauté' })[0]).toHaveAttribute('href', '/communaute')
  })

  it('gives a mentor the exercise management and students entries', async () => {
    renderApp('/tableau-de-bord', new FakeIdentityRepository(makeUser({ role: 'mentor' })), undefined, featureDeps())
    const nav = (await screen.findAllByRole('link', { name: 'Accueil' }))[0]!.closest('nav')!
    expect(within(nav).getByRole('link', { name: 'Exercices' })).toHaveAttribute('href', '/gestion/exercices')
    expect(within(nav).getByRole('link', { name: 'Mes étudiants' })).toHaveAttribute('href', '/suivi')
  })
})
