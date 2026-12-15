import { useMutation } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { Providers } from '@/app/providers'
import { makeQueryClient } from '@/app/query-client'
import { ApiError, NetworkError } from '@/shared/lib/http'

function Actions() {
  const saved = useMutation({ meta: { toast: 'toast.saved' }, mutationFn: async () => 1 })
  const generic = useMutation({ mutationFn: async () => 1 })
  const silent = useMutation({ meta: { toast: false }, mutationFn: async () => 1 })
  const offline = useMutation({ mutationFn: async () => { throw new NetworkError() } })
  const refused = useMutation({ mutationFn: async () => { throw new ApiError(400, { code: 'x', message: 'Refusé', details: {} }) } })
  return (
    <>
      {Object.entries({ saved, generic, silent, offline, refused }).map(([name, m]) => (
        <button key={name} type="button" onClick={() => m.mutate()}>{name}</button>
      ))}
    </>
  )
}

describe('toasts after each action', () => {
  it('confirms successes, reports outages and stays quiet otherwise', async () => {
    render(<Providers client={makeQueryClient()}><Actions /></Providers>)
    await userEvent.click(screen.getByRole('button', { name: 'saved' }))
    expect(await screen.findByText('Modifications enregistrées.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'generic' }))
    expect(await screen.findByText('C’est fait.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'silent' }))
    await userEvent.click(screen.getByRole('button', { name: 'refused' }))  // erreur métier : affichée par le formulaire
    await userEvent.click(screen.getByRole('button', { name: 'offline' }))
    expect(await screen.findByText(/connexion|réseau/i)).toBeInTheDocument()
    expect(screen.queryByText('Refusé')).toBeNull()
    expect(screen.getAllByRole('status')[0]?.children).toHaveLength(3)  // 3 bulles : saved, generic, offline
    await userEvent.click(screen.getAllByRole('button', { name: 'Fermer' })[0]!)
    expect(screen.queryByText('Modifications enregistrées.')).toBeNull()
  })
})
