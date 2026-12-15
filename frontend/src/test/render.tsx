import { QueryClient } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router-dom'

import type { Dependencies } from '@/app/dependencies-context'
import { Providers } from '@/app/providers'
import { routes } from '@/app/router'
import { makeExercisesUseCases } from '@/features/exercises/application/use-cases'
import { makeIdentityUseCases } from '@/features/identity/application/use-cases'
import { makeNotificationsUseCases } from '@/features/notifications/application/use-cases'

import { FakeExercisesRepository, FakeRunner } from './fake-exercises'
import { FakeNotifications } from './fake-notifications'

import type { FakeIdentityRepository } from './fake-identity'

export function renderApp(path: string, repo: FakeIdentityRepository, exercises = new FakeExercisesRepository(),
  extra: Partial<Dependencies> = {}) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  const utils = render(
    <Providers deps={{ identity: makeIdentityUseCases(repo), exercises: makeExercisesUseCases(exercises, new FakeRunner()),
      notifications: makeNotificationsUseCases(new FakeNotifications()), ...extra }} client={client}>
      <RouterProvider router={router} />
    </Providers>,
  )
  return { ...utils, router, exercises }
}
