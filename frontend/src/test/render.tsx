import { QueryClient } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router-dom'

import { Providers } from '@/app/providers'
import { routes } from '@/app/router'
import { makeIdentityUseCases } from '@/features/identity/application/use-cases'

import type { FakeIdentityRepository } from './fake-identity'

export function renderApp(path: string, repo: FakeIdentityRepository) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  const utils = render(
    <Providers deps={{ identity: makeIdentityUseCases(repo) }} client={client}>
      <RouterProvider router={router} />
    </Providers>,
  )
  return { ...utils, router }
}
