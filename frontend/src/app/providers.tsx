import { MutationCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useEffect, useState, type ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'

import { initI18n } from '@/shared/i18n'
import { ConfirmProvider } from '@/shared/ui/confirm'
import { toast, Toaster } from '@/shared/ui/toaster'
import { errorMessage } from '@/shared/lib/error-message'
import { ApiError, NetworkError } from '@/shared/lib/http'
import { useUiStore } from '@/shared/stores/ui-store'

import { DependenciesProvider, type Dependencies } from './dependencies'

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

/** Applique le thème (classe .dark) et la langue choisis dans le store d'interface. */
function UiSync() {
  const theme = useUiStore((s) => s.theme)
  const language = useUiStore((s) => s.language)
  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
  }, [theme])
  useEffect(() => {
    void initI18n().changeLanguage(language)
    document.documentElement.lang = language
  }, [language])
  return null
}

export function Providers({ children, deps, client }: { children: ReactNode; deps?: Partial<Dependencies>; client?: QueryClient }) {
  const [queryClient] = useState(() => client ?? makeQueryClient())
  const i18n = initI18n(useUiStore.getState().language)
  return (
    <I18nextProvider i18n={i18n}>
      <DependenciesProvider {...(deps && { value: deps })}>
        <QueryClientProvider client={queryClient}>
          <UiSync />
          <ConfirmProvider>{children}</ConfirmProvider>
          <Toaster />
        </QueryClientProvider>
      </DependenciesProvider>
    </I18nextProvider>
  )
}
