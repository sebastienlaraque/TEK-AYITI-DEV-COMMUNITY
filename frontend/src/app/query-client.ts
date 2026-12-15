import { MutationCache, QueryClient } from '@tanstack/react-query'

import { initI18n } from '@/shared/i18n'
import { errorMessage } from '@/shared/lib/error-message'
import { ApiError, NetworkError } from '@/shared/lib/http'
import { toast } from '@/shared/ui/toast-store'

declare module '@tanstack/react-query' {
  interface Register {
    /** toast : clé i18n du message de confirmation, ou false pour une action qui affiche déjà son résultat. */
    mutationMeta: { toast?: string | false }
  }
}

/** Une bulle après chaque action : confirmation si elle réussit ; en cas d'échec, seulement les pannes (réseau,
 * serveur) — les erreurs métier (4xx) sont déjà affichées à côté du formulaire concerné. */
export const toastMutationCache = () =>
  new MutationCache({
    onSuccess: (_data, _vars, _ctx, mutation) => {
      const key = mutation.meta?.toast
      if (key !== false) toast.success(initI18n().t(key ?? 'toast.done'))
    },
    onError: (err, _vars, _ctx, mutation) => {
      if (mutation.meta?.toast === false) return
      if (err instanceof NetworkError || (err instanceof ApiError && err.status >= 500)) toast.error(errorMessage(err, initI18n().t))
    },
  })

export function makeQueryClient() {
  return new QueryClient({
    mutationCache: toastMutationCache(),
    defaultOptions: {
      queries: {
        retry: (count, err) => !(err instanceof ApiError && err.status < 500) && count < 2,
        refetchOnWindowFocus: false,
      },
    },
  })
}
