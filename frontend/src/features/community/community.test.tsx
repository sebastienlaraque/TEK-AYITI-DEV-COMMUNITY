import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { parseTags } from '@/features/community/domain/community'
import { FakeCommunity, featureDeps, makeTopic } from '@/test/fake-features'
import { FakeIdentityRepository, makeUser } from '@/test/fake-identity'
import { renderApp } from '@/test/render'

describe('community', () => {
  it('parses tags', () => {
    expect(parseTags('Python, listes; python,\n, a,b,c,d,e')).toEqual(['python', 'listes', 'a', 'b', 'c'])
  })

  it('lists topics and shows the unread badge', async () => {
    renderApp('/communaute', new FakeIdentityRepository(makeUser()), undefined, featureDeps())
    expect(await screen.findByRole('link', { name: 'Comment trier une liste ?' })).toHaveAttribute('href', '/communaute/t1')
    expect(await screen.findByRole('link', { name: 'Messages, 3 non lu(s)' })).toBeInTheDocument()
  })

  it('creates a topic', async () => {
    const community = new FakeCommunity()
    const { router } = renderApp('/communaute/nouveau', new FakeIdentityRepository(makeUser()), undefined, featureDeps({ community }))
    await userEvent.type(await screen.findByLabelText('Titre'), 'Pourquoi mon test échoue ?')
    await userEvent.type(screen.getByLabelText('Détails'), 'AssertionError')
    await userEvent.type(screen.getByLabelText('Étiquettes'), 'Python, Tests')
    await userEvent.click(screen.getByRole('button', { name: 'Publier' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/communaute/new'))
    expect(community.topic_.tags).toEqual(['python', 'tests'])
  })

  it('replies, marks the best answer and never renders HTML', async () => {
    const community = new FakeCommunity()
    community.topic_ = makeTopic({ body: '<img src=x onerror=alert(1)>' })
    renderApp('/communaute/t1', new FakeIdentityRepository(makeUser()), undefined, featureDeps({ community }))
    expect(await screen.findByText('<img src=x onerror=alert(1)>')).toBeInTheDocument()
    expect(document.querySelector('img[src="x"]')).toBeNull()
    await userEvent.type(screen.getByLabelText('Votre réponse'), 'Utilisez sorted().')
    await userEvent.click(screen.getByRole('button', { name: 'Répondre' }))
    expect(await screen.findByText('Utilisez sorted().')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Meilleure réponse' }))
    await waitFor(() => expect(community.topic_.solutionId).toBe('r1'))
  })

  it('reports a topic', async () => {
    const community = new FakeCommunity()
    community.topic_ = makeTopic({ canEdit: false, canMarkSolution: false })
    renderApp('/communaute/t1', new FakeIdentityRepository(makeUser()), undefined, featureDeps({ community }))
    await userEvent.click((await screen.findAllByRole('button', { name: 'Signaler' }))[0]!)
    await userEvent.type(screen.getByLabelText('Motif'), 'Hors sujet')
    await userEvent.click(screen.getByRole('button', { name: 'Envoyer' }))
    await waitFor(() => expect(community.reports).toEqual(['topic:t1:Hors sujet']))
  })

  it('shows the inbox and sends a private message', async () => {
    const community = new FakeCommunity()
    const { unmount } = renderApp('/messages', new FakeIdentityRepository(makeUser()), undefined, featureDeps({ community }))
    expect(await screen.findByText('Somme')).toBeInTheDocument()
    unmount()
    renderApp('/messages/e1', new FakeIdentityRepository(makeUser()), undefined, featureDeps({ community }))
    await userEvent.type(await screen.findByLabelText(/votre message/i), 'Je bloque sur la boucle')
    await userEvent.click(screen.getByRole('button', { name: 'Envoyer' }))
    expect(await screen.findByText('Je bloque sur la boucle')).toBeInTheDocument()
  })
})

describe('communities', () => {
  it('lets a student join an open community', async () => {
    const community = new FakeCommunity()
    renderApp('/communautes', new FakeIdentityRepository(makeUser()), undefined, featureDeps({ community }))
    expect(await screen.findByRole('link', { name: 'Python L1' })).toHaveAttribute('href', '/communautes/c1')
    expect(screen.queryByText('Nouvelle communauté')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Demander à rejoindre' }))
    expect(await screen.findByText('Demande en attente')).toBeInTheDocument()
    expect(community.spaces[0]!.membershipStatus).toBe('pending')
    expect(screen.queryByRole('button', { name: 'Demander à rejoindre' })).not.toBeInTheDocument()
  })

  it('lets an admin approve or reject join requests', async () => {
    const community = new FakeCommunity()
    community.spaces[0]!.canManage = true
    community.spaces[0]!.isMember = true
    const admin = makeUser({ id: 'a1', role: 'admin' })
    renderApp('/communautes/c1', new FakeIdentityRepository(admin), undefined, featureDeps({ community }))
    expect(await screen.findByText('Paul Demande')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Accepter' }))
    await waitFor(() => expect(community.decisions).toEqual(['u7:true']))
    expect(await screen.findByText('Aucune demande en attente.')).toBeInTheDocument()
  })

  it('shows the rejected status to the student', async () => {
    const community = new FakeCommunity()
    community.spaces[0]!.membershipStatus = 'rejected'
    renderApp('/communautes/c1', new FakeIdentityRepository(makeUser()), undefined, featureDeps({ community }))
    expect(await screen.findByText('Votre demande a été refusée.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Demander à rejoindre' })).not.toBeInTheDocument()
  })

  it('lets an admin create a community and add a member', async () => {
    const community = new FakeCommunity()
    const admin = makeUser({ id: 'a1', role: 'admin' })
    const { router } = renderApp('/communautes', new FakeIdentityRepository(admin), undefined, featureDeps({ community }))
    await userEvent.type(await screen.findByLabelText('Nom'), 'Équipe pédagogique')
    await userEvent.selectOptions(screen.getByLabelText('Visibilité'), 'closed')
    await userEvent.click(screen.getByRole('button', { name: /créer la communauté/i }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/communautes/c2'))
    expect(community.spaces[1]).toMatchObject({ name: 'Équipe pédagogique', visibility: 'closed' })
    await userEvent.type(await screen.findByLabelText('Ajouter par e-mail'), 'prof@x.co')
    await userEvent.click(screen.getByRole('button', { name: 'Ajouter' }))
    expect(await screen.findByText('prof@x.co')).toBeInTheDocument()
  })

  it('posts a topic inside a community', async () => {
    const community = new FakeCommunity()
    community.spaces[0]!.isMember = true
    renderApp('/communaute/nouveau?c=c1', new FakeIdentityRepository(makeUser()), undefined, featureDeps({ community }))
    await userEvent.type(await screen.findByLabelText('Titre'), 'Bonjour la classe')
    await userEvent.type(screen.getByLabelText('Détails'), 'Présentez-vous')
    await waitFor(() => expect(screen.getByLabelText('Où publier ?')).toHaveValue('c1'))
    await userEvent.click(screen.getByRole('button', { name: 'Publier' }))
    await waitFor(() => expect(community.topic_.title).toBe('Bonjour la classe'))
  })
})

  it('lets a teacher submit a community creation request', async () => {
    const community = new FakeCommunity()
    const { router } = renderApp('/communautes/proposer', new FakeIdentityRepository(makeUser({ role: 'mentor' })), undefined,
      featureDeps({ community }))
    await userEvent.type(await screen.findByLabelText('Nom'), 'Club Python')
    await userEvent.type(screen.getByLabelText('Catégorie'), 'Club')
    await userEvent.type(screen.getByLabelText('Objectif'), 'Progresser ensemble')
    await userEvent.click(screen.getByRole('button', { name: 'Soumettre la demande' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/communautes/demandes'))
    expect(community.requestsList.map((c) => c.name)).toEqual(['Club Python'])
    expect(community.requestsList[0]!.approvalStatus).toBe('pending')
  })

  it('lets an admin reject a request with a reason', async () => {
    const community = new FakeCommunity()
    community.requestsList = [{ ...community.spaces[0]!, id: 'r1', name: 'Club Python', approvalStatus: 'pending',
      isPublished: false, category: 'Club', requestedBy: { id: 'u7', fullName: 'Paul Prof', role: 'mentor', avatarVersion: 0 } }]
    renderApp('/communautes/demandes', new FakeIdentityRepository(makeUser({ role: 'admin' })), undefined, featureDeps({ community }))
    await userEvent.click(await screen.findByRole('button', { name: 'Refuser' }))
    await userEvent.type(screen.getByLabelText('Motif du refus'), 'Doublon avec une communauté existante.')
    await userEvent.click(screen.getByRole('button', { name: 'Refuser' }))
    await waitFor(() => expect(community.requestsList[0]!.approvalStatus).toBe('rejected'))
    expect(community.requestsList[0]!.rejectionReason).toContain('Doublon')
  })
