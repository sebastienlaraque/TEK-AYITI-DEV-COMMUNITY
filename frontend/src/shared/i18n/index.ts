import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'

import en from './en'
import fr from './fr'
import ht from './ht'

export const LANGUAGES = [
  { code: 'fr', label: 'Français' },
  { code: 'en', label: 'English' },
  { code: 'ht', label: 'Kreyòl ayisyen' },
] as const
export type Language = (typeof LANGUAGES)[number]['code']

export function initI18n(lng: Language = 'fr') {
  if (!i18n.isInitialized) {
    void i18n.use(initReactI18next).init({
      resources: { fr: { translation: fr }, en: { translation: en }, ht: { translation: ht } },
      lng,
      fallbackLng: 'fr',
      interpolation: { escapeValue: false },
    })
  }
  return i18n
}
