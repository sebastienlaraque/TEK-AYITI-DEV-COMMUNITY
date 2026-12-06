import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'

import en from './en'
import fr from './fr'
import enExtra from './extra/en'
import frExtra from './extra/fr'
import htExtra from './extra/ht'
import ht from './ht'

type Tree = { [key: string]: string | Tree }

/** Fusion profonde : les textes des nouvelles fonctionnalités complètent les espaces de noms existants. */
export function deepMerge(base: Tree, extra: Tree): Tree {
  const out: Tree = { ...base }
  for (const [k, v] of Object.entries(extra)) {
    const current = out[k]
    out[k] = typeof v === 'object' && typeof current === 'object' ? deepMerge(current, v) : v
  }
  return out
}

export const LANGUAGES = [
  { code: 'fr', label: 'Français' },
  { code: 'en', label: 'English' },
  { code: 'ht', label: 'Kreyòl ayisyen' },
] as const
export type Language = (typeof LANGUAGES)[number]['code']

export function initI18n(lng: Language = 'fr') {
  if (!i18n.isInitialized) {
    void i18n.use(initReactI18next).init({
      resources: {
        fr: { translation: deepMerge(fr, frExtra) },
        en: { translation: deepMerge(en, enExtra) },
        ht: { translation: deepMerge(ht, htExtra) },
      },
      lng,
      fallbackLng: 'fr',
      interpolation: { escapeValue: false },
    })
  }
  return i18n
}
