import { create } from 'zustand'
import { persist } from 'zustand/middleware'

import type { Language } from '@/shared/i18n'

export type Theme = 'light' | 'dark'

interface UiState {
  theme: Theme
  language: Language
  mobileNavOpen: boolean
  setTheme: (theme: Theme) => void
  toggleTheme: () => void
  setLanguage: (language: Language) => void
  setMobileNavOpen: (open: boolean) => void
}

const prefersDark = () => typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: dark)').matches

/** État d'interface uniquement (jamais de données serveur ici : elles vivent dans TanStack Query). */
export const useUiStore = create<UiState>()(
  persist(
    (set, get) => ({
      theme: prefersDark() ? 'dark' : 'light',
      language: 'fr',
      mobileNavOpen: false,
      setTheme: (theme) => set({ theme }),
      toggleTheme: () => set({ theme: get().theme === 'dark' ? 'light' : 'dark' }),
      setLanguage: (language) => set({ language }),
      setMobileNavOpen: (mobileNavOpen) => set({ mobileNavOpen }),
    }),
    { name: 'tek-ui', partialize: ({ theme, language }) => ({ theme, language }) },
  ),
)
