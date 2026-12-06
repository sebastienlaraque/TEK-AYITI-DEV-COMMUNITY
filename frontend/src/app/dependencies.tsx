import { createContext, useContext, type ReactNode } from 'react'

import { makeIdentityUseCases, type IdentityUseCases } from '@/features/identity/application/use-cases'
import { httpIdentityRepository } from '@/features/identity/infrastructure/http-identity-repository'

/** Racine de composition : seul endroit qui relie les use cases à leurs implémentations HTTP. */
export interface Dependencies {
  identity: IdentityUseCases
}

export const defaultDependencies: Dependencies = {
  identity: makeIdentityUseCases(httpIdentityRepository),
}

const DependenciesContext = createContext<Dependencies>(defaultDependencies)

export function DependenciesProvider({ value, children }: { value?: Dependencies; children: ReactNode }) {
  return <DependenciesContext.Provider value={value ?? defaultDependencies}>{children}</DependenciesContext.Provider>
}

export function useDependencies(): Dependencies {
  return useContext(DependenciesContext)
}
