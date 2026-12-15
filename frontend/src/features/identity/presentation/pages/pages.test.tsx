import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { FakeIdentityRepository, makeUser, PASSWORD } from '@/test/fake-identity'
import { renderApp } from '@/test/render'

describe('identity pages', () => {
  it('shows the landing page to visitors', async () => {
    renderApp('/', new FakeIdentityRepository())
    expect(await screen.findByRole('heading', { name: /apprendre à coder/i })).toBeInTheDocument()
  })

  it('validates the login form before calling the API', async () => {
    const repo = new FakeIdentityRepository()
    renderApp('/connexion', repo)
    await userEvent.click(await screen.findByRole('button', { name: /se connecter/i }))
    expect(await screen.findAllByText(/obligatoire/i)).toHaveLength(2)
    expect(repo.calls).toEqual([])
  })

  it('logs in and lands on the dashboard', async () => {
    const repo = new FakeIdentityRepository(null, [makeUser()])
    const { router } = renderApp('/connexion', repo)
    await userEvent.type(await screen.findByLabelText(/adresse e-mail/i), 'ana@example.com')
    await userEvent.type(screen.getByLabelText(/^mot de passe$/i), PASSWORD)
    await userEvent.click(screen.getByRole('button', { name: /se connecter/i }))
    expect(await screen.findByRole('heading', { name: /bonjour ana/i })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/tableau-de-bord')
  })

  it('shows API errors on failed login', async () => {
    renderApp('/connexion', new FakeIdentityRepository(null, [makeUser()]))
    await userEvent.type(await screen.findByLabelText(/adresse e-mail/i), 'ana@example.com')
    await userEvent.type(screen.getByLabelText(/^mot de passe$/i), 'wrong-password')
    await userEvent.click(screen.getByRole('button', { name: /se connecter/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/incorrect/i)
  })

  it('maps server field errors on registration', async () => {
    renderApp('/inscription', new FakeIdentityRepository(null, [makeUser()]))
    await userEvent.type(await screen.findByLabelText(/nom complet/i), 'Jean Baptiste')
    await userEvent.type(screen.getByLabelText(/adresse e-mail/i), 'ana@example.com')
    await userEvent.type(screen.getByLabelText(/^mot de passe$/i), PASSWORD)
    await userEvent.click(screen.getByRole('button', { name: /créer mon compte/i }))
    expect(await screen.findByText('Déjà utilisée.')).toBeInTheDocument()
  })

  it('registers and opens the session right away, without any emailed code', async () => {
    const repo = new FakeIdentityRepository()
    const { router } = renderApp('/inscription', repo)
    await userEvent.type(await screen.findByLabelText(/nom complet/i), 'Jean Baptiste')
    await userEvent.type(screen.getByLabelText(/adresse e-mail/i), 'jean@example.com')
    await userEvent.type(screen.getByLabelText(/^mot de passe$/i), PASSWORD)
    await userEvent.click(screen.getByRole('button', { name: /créer mon compte/i }))
    expect(await screen.findByRole('heading', { name: /bonjour jean/i })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/tableau-de-bord')
  })

  it('sends old verification links to the login page', async () => {
    const { router } = renderApp('/verifier-email', new FakeIdentityRepository())
    expect(await screen.findByRole('button', { name: /se connecter/i })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/connexion')
  })

  it('sends old reset links to the forgotten password page', async () => {
    const { router } = renderApp('/reinitialiser-mot-de-passe?uid=x&token=y', new FakeIdentityRepository())
    expect(await screen.findByRole('heading', { name: /mot de passe oublié/i })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/mot-de-passe-oublie')
  })

  it('redirects anonymous users from protected routes to login', async () => {
    const { router } = renderApp('/profil', new FakeIdentityRepository())
    await waitFor(() => expect(router.state.location.pathname).toBe('/connexion'))
  })

  it('keeps students out of the admin area', async () => {
    const { router } = renderApp('/admin/utilisateurs', new FakeIdentityRepository(makeUser()))
    await waitFor(() => expect(router.state.location.pathname).toBe('/tableau-de-bord'))
  })

  it('lets an admin change a user role', async () => {
    const admin = makeUser({ id: '22222222-2222-4222-8222-222222222222', role: 'admin', fullName: 'Admin Root', email: 'root@x.co' })
    const student = makeUser()
    const repo = new FakeIdentityRepository(admin, [admin, student])
    renderApp('/admin/utilisateurs', repo)
    const select = await screen.findByLabelText(/rôle — ana pierre/i)
    await userEvent.selectOptions(select, 'mentor')
    expect(await screen.findByText(/utilisateur mis à jour/i)).toBeInTheDocument()
    expect(student.role).toBe('mentor')
  })

  it('lets an admin reset a password and shows the temporary one once', async () => {
    const admin = makeUser({ id: '22222222-2222-4222-8222-222222222222', role: 'admin', fullName: 'Admin Root', email: 'root@x.co' })
    const student = makeUser()
    const repo = new FakeIdentityRepository(admin, [admin, student])
    renderApp('/admin/utilisateurs', repo)
    expect(screen.queryByRole('button', { name: /réinitialiser le mot de passe de admin root/i })).toBeNull()  // pas soi-même
    await userEvent.click(await screen.findByRole('button', { name: /réinitialiser le mot de passe de ana pierre/i }))
    await userEvent.click(await screen.findByRole('button', { name: /^réinitialiser le mot de passe$/i }))  // confirmation
    expect(await screen.findByText('Xk7m-p4Qz-9tRw-b3Nc')).toBeInTheDocument()
    expect(screen.getByText(/mot de passe provisoire de ana pierre/i)).toHaveTextContent('ana@example.com')
    expect(repo.calls).toContain(`admin-reset:${student.id}`)
    await userEvent.click(screen.getByRole('button', { name: /j’ai transmis le mot de passe/i }))
    expect(screen.queryByText('Xk7m-p4Qz-9tRw-b3Nc')).toBeNull()
  })

  it('tells users to contact an administrator for a forgotten password', async () => {
    renderApp('/mot-de-passe-oublie', new FakeIdentityRepository())
    expect(await screen.findByText(/contactez un administrateur/i)).toBeInTheDocument()
    expect(screen.queryByLabelText(/adresse e-mail/i)).toBeNull()
  })

  it('switches language to Haitian Creole', async () => {
    renderApp('/', new FakeIdentityRepository())
    await userEvent.selectOptions((await screen.findAllByLabelText(/langue/i))[0]!, 'ht')
    expect(await screen.findByRole('heading', { name: /aprann kode/i })).toBeInTheDocument()
  })
})
