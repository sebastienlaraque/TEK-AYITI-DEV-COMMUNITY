import { QueryClientProvider, type QueryClient } from '@tanstack/react-query'
import { useEffect, useState, type ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'

import { initI18n } from '@/shared/i18n'
import { ConfirmProvider } from '@/shared/ui/confirm'
import { Toaster } from '@/shared/ui/toaster'
import { useUiStore } from '@/shared/stores/ui-store'

import { DependenciesProvider } from './dependencies'
import type { Dependencies } from './dependencies-context'
import { makeQueryClient } from './query-client'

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
