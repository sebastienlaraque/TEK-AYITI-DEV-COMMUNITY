import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { useDependencies } from '@/app/dependencies-context'

const KEY = ['notifications'] as const

/** Rafraîchie toutes les minutes, seulement quand l'onglet est visible (comportement par défaut). */
export function useNotifications(enabled: boolean) {
  const { notifications } = useDependencies()
  return useQuery({ queryKey: KEY, queryFn: () => notifications.latest(), enabled, refetchInterval: 60_000 })
}

export function useMarkNotificationsRead() {
  const { notifications } = useDependencies()
  const qc = useQueryClient()
  return useMutation({
    meta: { toast: false },
    mutationFn: (id?: number) => (id === undefined ? notifications.markAllRead() : notifications.markRead(id)),
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
}
