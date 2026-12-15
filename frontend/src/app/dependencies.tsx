import type { ReactNode } from 'react'

import { defaultDependencies, DependenciesContext, type Dependencies } from './dependencies-context'

export function DependenciesProvider({ value, children }: { value?: Partial<Dependencies>; children: ReactNode }) {
  return <DependenciesContext.Provider value={{ ...defaultDependencies, ...value }}>{children}</DependenciesContext.Provider>
}
