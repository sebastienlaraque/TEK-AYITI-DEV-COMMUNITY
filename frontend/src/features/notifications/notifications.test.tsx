import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { makeNotificationsUseCases } from '@/features/notifications/application/use-cases'
import { FakeIdentityRepository, makeUser } from '@/test/fake-identity'
import { FakeNotifications } from '@/test/fake-notifications'
import { renderApp } from '@/test/render'

const at = new Date('2026-12-01T10:00:00Z')

describe('notification bell', () => {
  it('shows unread notifications, opens their page and marks them read', async () => {
    const user = makeUser()
    const repo = new FakeNotifications([
      { id: 1, kind: 'exercise.published', title: 'Nouvel exercice : Collatz', body: 'Suite', link: '/exercices', createdAt: at, read: false },
      { id: 2, kind: 'message.new', title: 'Nouveau message de M. Pierre', body: '', link: '/messages', createdAt: at, read: false },
      { id: 3, kind: 'user.active', title: 'Votre compte est actif', body: '', link: '', createdAt: at, read: true },
    ])
    const { router } = renderApp('/tableau-de-bord', new FakeIdentityRepository(user, [user]), undefined,
      { notifications: makeNotificationsUseCases(repo) })
    const bell = (await screen.findAllByRole('button', { name: /notifications — 2 non lue/i }))[0]!
    await userEvent.click(bell)
    expect(screen.getByRole('dialog', { name: 'Notifications' })).toBeInTheDocument()
    expect(screen.getByText('Votre compte est actif')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /nouvel exercice : collatz/i }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/exercices'))
    expect(repo.items.find((n) => n.id === 1)?.read).toBe(true)
    expect(screen.queryByRole('dialog')).toBeNull()

    await userEvent.click((await screen.findAllByRole('button', { name: /notifications — 1 non lue/i }))[0]!)
    await userEvent.click(screen.getByRole('button', { name: /tout marquer comme lu/i }))
    await waitFor(() => expect(repo.items.every((n) => n.read)).toBe(true))
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('is not shown to visitors', async () => {
    renderApp('/', new FakeIdentityRepository())
    await screen.findByRole('heading', { name: /apprendre à coder/i })
    expect(screen.queryByRole('button', { name: /^notifications/i })).toBeNull()
  })
})
