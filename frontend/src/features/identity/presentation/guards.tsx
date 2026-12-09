import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'

import { LoadingState } from '@/shared/ui/states'

import { hasRole, type Role } from '../domain/user'
import { useCurrentUser } from './hooks'

/** Protège une route : connexion requise, et éventuellement un rôle. */
export function RequireAuth({ roles, children }: { roles?: Role[]; children: ReactNode }) {
  const { data: user, isPending } = useCurrentUser()
  const location = useLocation()
  if (isPending) return <LoadingState />
  if (!user) return <Navigate to="/connexion" replace state={{ from: location.pathname + location.search }} />
  if (roles && !hasRole(user, ...roles)) return <Navigate to="/tableau-de-bord" replace />
  return <>{children}</>
}

/** Pages réservées aux visiteurs (connexion, inscription) : un utilisateur connecté va au tableau de bord. */
export function GuestOnly({ children }: { children: ReactNode }) {
  const { data: user, isPending } = useCurrentUser()
  if (isPending) return <LoadingState />
  if (user) return <Navigate to="/tableau-de-bord" replace />
  return <>{children}</>
}
