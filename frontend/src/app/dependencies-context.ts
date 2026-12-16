import { createContext, useContext } from 'react'

import { makeAdminUseCases, type AdminUseCases } from '@/features/admin/application/use-cases'
import { httpAdminRepository } from '@/features/admin/infrastructure/http-admin-repository'
import { makeCommunityUseCases, type CommunityUseCases } from '@/features/community/application/use-cases'
import { httpCommunityRepository } from '@/features/community/infrastructure/http-community-repository'
import { makeExercisesUseCases, type ExercisesUseCases } from '@/features/exercises/application/use-cases'
import { httpExercisesRepository } from '@/features/exercises/infrastructure/http-exercises-repository'
import { PyodideRunner } from '@/features/exercises/infrastructure/pyodide-runner'
import { makeIdentityUseCases, type IdentityUseCases } from '@/features/identity/application/use-cases'
import { httpIdentityRepository } from '@/features/identity/infrastructure/http-identity-repository'
import { makeLiveUseCases, type LiveUseCases } from '@/features/live/application/use-cases'
import { httpLiveRepository } from '@/features/live/infrastructure/http-live-repository'
import { pyodideScriptRunner } from '@/features/live/infrastructure/pyodide-script-runner'
import { wsLiveConnector } from '@/features/live/infrastructure/ws-live-connection'
import { makeLearningUseCases, type LearningUseCases } from '@/features/learning/application/use-cases'
import { httpLearningRepository } from '@/features/learning/infrastructure/http-learning-repository'
import { makeNotificationsUseCases, type NotificationsUseCases } from '@/features/notifications/application/use-cases'
import { httpNotificationsRepository } from '@/features/notifications/infrastructure/http-notifications-repository'
import { makeProjectsUseCases, type ProjectsUseCases } from '@/features/projects/application/use-cases'
import { httpProjectsRepository } from '@/features/projects/infrastructure/http-projects-repository'

/** Racine de composition : seul endroit qui relie les use cases à leurs implémentations HTTP. */
export interface Dependencies {
  identity: IdentityUseCases
  exercises: ExercisesUseCases
  learning: LearningUseCases
  community: CommunityUseCases
  projects: ProjectsUseCases
  admin: AdminUseCases
  notifications: NotificationsUseCases
  live: LiveUseCases
}

// Un seul Web Worker Pyodide pour les exercices et le live coding.
const pythonRunner = new PyodideRunner()

export const defaultDependencies: Dependencies = {
  identity: makeIdentityUseCases(httpIdentityRepository),
  exercises: makeExercisesUseCases(httpExercisesRepository, pythonRunner),
  learning: makeLearningUseCases(httpLearningRepository),
  community: makeCommunityUseCases(httpCommunityRepository),
  projects: makeProjectsUseCases(httpProjectsRepository),
  admin: makeAdminUseCases(httpAdminRepository),
  notifications: makeNotificationsUseCases(httpNotificationsRepository),
  live: makeLiveUseCases(httpLiveRepository, wsLiveConnector, pyodideScriptRunner(pythonRunner)),
}

export const DependenciesContext = createContext<Dependencies>(defaultDependencies)

export function useDependencies(): Dependencies {
  return useContext(DependenciesContext)
}
