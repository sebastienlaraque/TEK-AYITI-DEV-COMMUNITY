import { act, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { makeLiveUseCases } from '@/features/live/application/use-cases'
import type { LiveConnector } from '@/features/live/application/ports'
import { canWrite, reduce, type LiveCommand, type LiveEvent, type LiveRoomState } from '@/features/live/domain/live'
import { toEvent } from '@/features/live/infrastructure/dto'
import { featureDeps } from '@/test/fake-features'
import { FakeIdentityRepository, makeUser } from '@/test/fake-identity'
import { renderApp } from '@/test/render'

const teacher = makeUser({ id: 't1', role: 'mentor', fullName: 'Prof Jean' })
const ana = makeUser({ id: 's1', role: 'student', fullName: 'Ana Pierre' })

const room = (over: Partial<LiveRoomState> = {}): LiveRoomState => ({
  id: 'r1', title: 'Boucles', host: { id: 't1', name: 'Prof Jean', role: 'mentor' }, code: '', version: 0, writerId: 't1',
  viewers: [{ id: 't1', name: 'Prof Jean', role: 'mentor' }, { id: 's1', name: 'Ana Pierre', role: 'student' }],
  lastRun: null, runningBy: null, closed: false, ...over,
})

describe('live coding domain', () => {
  it('lets only the writer edit and ignores the echo of its own keystrokes', () => {
    const s = room({ code: 'abc' })
    expect(canWrite(s, 't1')).toBe(true)
    expect(canWrite(s, 's1')).toBe(false)
    expect(reduce(s, { type: 'update', code: 'old', version: 1, by: 't1' }, 't1')).toMatchObject({ code: 'abc', version: 1 })
    expect(reduce(s, { type: 'update', code: 'new', version: 1, by: 't1' }, 's1')).toMatchObject({ code: 'new', version: 1 })
    expect(reduce(s, { type: 'closed' }, 's1')?.closed).toBe(true)
  })

  it('parses server messages and rejects unknown ones', () => {
    expect(toEvent({ type: 'writer', writer_id: 's1', version: 3 })).toEqual({ type: 'writer', writerId: 's1', version: 3 })
    expect(toEvent({ type: 'run', run: { by: 't1', output: '2', ok: true, at: '2026-01-01T00:00:00Z' } })?.type).toBe('run')
    expect(toEvent({ type: 'boom' })).toBeNull()
  })
})

/** Faux serveur temps réel : mémorise les ordres envoyés et laisse le test pousser des événements. */
function fakeServer(initial: LiveRoomState) {
  const sent: LiveCommand[] = []
  let push: (e: LiveEvent) => void = () => {}
  const connect: LiveConnector = (_id, { onEvent, onStatus }) => {
    push = onEvent
    queueMicrotask(() => {
      onStatus('open')
      onEvent({ type: 'state', room: initial })
    })
    return { send: (c) => sent.push(c), close: () => {} }
  }
  const live = makeLiveUseCases(
    { list: async () => [], start: async () => initial, close: async () => {} },
    connect,
    { runScript: async (code) => ({ output: `ran:${code}`, ok: true }) },
  )
  return { live, sent, push: (e: LiveEvent) => act(() => push(e)) }
}

describe('live coding page', () => {
  it('lets the host write, run, and hand over to a student', async () => {
    const srv = fakeServer(room())
    renderApp('/live/r1', new FakeIdentityRepository(teacher), undefined, { ...featureDeps(), live: srv.live })
    const editor = await screen.findByLabelText('Éditeur partagé')
    await userEvent.type(editor, 'print(1)')
    await waitFor(() => expect(srv.sent.some((c) => c.op === 'edit' && c.code === 'print(1)')).toBe(true))

    await userEvent.click(screen.getByRole('button', { name: /Exécuter/ }))
    await waitFor(() => expect(srv.sent).toContainEqual({ op: 'run', output: 'ran:print(1)', ok: true }))
    expect(srv.sent).toContainEqual({ op: 'running' })

    await userEvent.click(screen.getByRole('button', { name: /Donner la main/ }))
    expect(srv.sent).toContainEqual({ op: 'pass', user_id: 's1' })
    expect(screen.getByRole('button', { name: /Terminer la séance/ })).toBeInTheDocument()
  })

  it('shows a student the shared code read-only and the broadcast output', async () => {
    const srv = fakeServer(room({ code: 'print(42)' }))
    renderApp('/live/r1', new FakeIdentityRepository(ana), undefined, { ...featureDeps(), live: srv.live })
    const editor = await screen.findByLabelText('Éditeur partagé')
    expect(editor).toHaveValue('print(42)')
    expect(editor).toHaveAttribute('readonly')
    expect(screen.queryByRole('button', { name: /Exécuter/ })).not.toBeInTheDocument()

    srv.push({ type: 'update', code: 'print(43)', version: 1, by: 't1' })
    srv.push({ type: 'run', run: { by: 't1', output: '43', ok: true, at: new Date() } })
    expect(screen.getByLabelText('Éditeur partagé')).toHaveValue('print(43)')
    expect(screen.getByText('43')).toBeInTheDocument()

    srv.push({ type: 'writer', writerId: 's1', version: 1 })
    expect(screen.getByLabelText('Éditeur partagé')).not.toHaveAttribute('readonly')
    expect(screen.getByRole('button', { name: /Rendre la main/ })).toBeInTheDocument()
  })
})

describe('live coding feedback (first classroom test)', () => {
  it('lets another teacher hand over the pen and counts watching students', async () => {
    const other = makeUser({ id: 't2', role: 'mentor', fullName: 'Prof Marie' })
    const srv = fakeServer(room({ viewers: [...room().viewers, { id: 't2', name: 'Prof Marie', role: 'mentor' }] }))
    renderApp('/live/r1', new FakeIdentityRepository(other), undefined, { ...featureDeps(), live: srv.live })
    expect(await screen.findByText('1 étudiant(s) regardent')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /Donner la main/ }))
    expect(srv.sent).toContainEqual({ op: 'pass', user_id: 's1' })
    await userEvent.click(screen.getByRole('button', { name: /Reprendre la main/ }))
    expect(srv.sent).toContainEqual({ op: 'pass', user_id: 't2' })
    expect(screen.queryByRole('button', { name: /Terminer la séance/ })).not.toBeInTheDocument()
  })

  it('never capitalises code typed on a phone keyboard', async () => {
    const srv = fakeServer(room())
    renderApp('/live/r1', new FakeIdentityRepository(teacher), undefined, { ...featureDeps(), live: srv.live })
    const editor = await screen.findByLabelText('Éditeur partagé')
    expect(editor).toHaveAttribute('autocapitalize', 'off')
    expect(editor).toHaveAttribute('autocorrect', 'off')
  })
})
