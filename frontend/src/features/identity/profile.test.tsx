import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { featureDeps } from '@/test/fake-features'
import { FakeIdentityRepository, makeUser, OTP, PASSWORD } from '@/test/fake-identity'
import { renderApp } from '@/test/render'

describe('profile, avatar, public profile and dashboard', () => {
  it('uploads an avatar and rejects other files', async () => {
    const repo = new FakeIdentityRepository(makeUser())
    renderApp('/profil', repo, undefined, featureDeps())
    const input = await screen.findByLabelText(/changer la photo/i)
    await userEvent.upload(input, new File(['x'], 'notes.txt', { type: 'text/plain' }), { applyAccept: false })
    expect(await screen.findByText(/format non pris en charge/i)).toBeInTheDocument()
    await userEvent.upload(input, new File([new Uint8Array([137, 80, 78, 71])], 'moi.png', { type: 'image/png' }))
    await waitFor(() => expect(repo.current?.avatarVersion).toBe(1))
  })

  it('saves the class / group', async () => {
    const repo = new FakeIdentityRepository(makeUser())
    renderApp('/profil', repo, undefined, featureDeps())
    await userEvent.type(await screen.findByLabelText('Classe ou groupe'), 'L1 Info')
    await userEvent.click(screen.getByRole('button', { name: 'Enregistrer' }))
    await waitFor(() => expect(repo.current?.groupName).toBe('L1 Info'))
  })

  it('shows a public profile', async () => {
    const other = makeUser({ id: 'o1', fullName: 'Bob Top', groupName: 'L1' })
    renderApp('/membres/o1', new FakeIdentityRepository(makeUser(), [other]), undefined, featureDeps())
    expect(await screen.findByRole('heading', { name: 'Bob Top' })).toBeInTheDocument()
    expect(screen.getByText('150')).toBeInTheDocument()
  })

  it('every dashboard tile leads to a page (nothing « coming soon »)', async () => {
    for (const role of ['student', 'mentor', 'admin'] as const) {
      const { unmount } = renderApp('/tableau-de-bord', new FakeIdentityRepository(makeUser({ role })), undefined, featureDeps())
      await screen.findByRole('heading', { name: /bonjour/i })
      expect(screen.queryByText(/bientôt disponible/i)).not.toBeInTheDocument()
      unmount()
    }
  })

  it('tells a pending registrant to wait for approval', async () => {
    const repo = new FakeIdentityRepository()
    // Inscriptions soumises à approbation : l'adresse est vérifiée, mais aucune session n'est ouverte.
    repo.verifyEmail = async (email) => makeUser({ email, fullName: 'Jean Baptiste', status: 'pending' })
    const { router } = renderApp('/inscription', repo, undefined, featureDeps())
    await userEvent.type(await screen.findByLabelText(/nom complet/i), 'Jean Baptiste')
    await userEvent.type(screen.getByLabelText(/adresse e-mail/i), 'jean@example.com')
    await userEvent.type(screen.getByLabelText(/^mot de passe$/i), PASSWORD)
    await userEvent.click(screen.getByRole('button', { name: /créer mon compte/i }))
    await userEvent.type(await screen.findByLabelText(/code reçu par e-mail/i), OTP)
    await userEvent.click(screen.getByRole('button', { name: /vérifier et continuer/i }))
    expect(await screen.findByText(/doit encore être validée par un administrateur/i)).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/verifier-email')
    expect(repo.current).toBeNull()
  })
})
