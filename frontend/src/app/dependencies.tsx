import { createContext, useContext, type ReactNode } from 'react'

import { makeExercisesUseCases, type ExercisesUseCases } from '@/features/exercises/application/use-cases'
import { httpExercisesRepository } from '@/features/exercises/infrastructure/http-exercises-repository'
import { PyodideRunner } from '@/features/exercises/infrastructure/pyodide-runner'
import { makeIdentityUseCases, type IdentityUseCases } from '@/features/identity/application/use-cases'
import { httpIdentityRepository } from '@/features/identity/infrastructure/http-identity-repository'

/** Racine de composition : seul endroit qui relie les use cases à leurs implémentations HTTP. */
export interface Dependencies {
  identity: IdentityUseCases
  exercises: ExercisesUseCases
}

export const defaultDependencies: Dependencies = {
  identity: makeIdentityUseCases(httpIdentityRepository),
  exercises: makeExercisesUseCases(httpExercisesRepository, new PyodideRunner()),
}

const DependenciesContext = createContext<Dependencies>(defaultDependencies)

export function DependenciesProvider({ value, children }: { value?: Dependencies; children: ReactNode }) {
  return <DependenciesContext.Provider value={value ?? defaultDependencies}>{children}</DependenciesContext.Provider>
}

export function useDependencies(): Dependencies {
  return useContext(DependenciesContext)
}
