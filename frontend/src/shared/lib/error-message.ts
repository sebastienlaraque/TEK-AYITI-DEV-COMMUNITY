import type { TFunction } from 'i18next'

import { ApiError, NetworkError } from './http'

/** Message lisible pour l'utilisateur ; les messages métier de l'API sont déjà traduits (FR) côté serveur. */
export function errorMessage(err: unknown, t: TFunction): string {
  if (err instanceof NetworkError) return t('common.network')
  if (err instanceof ApiError && err.status < 500 && err.message) return err.message
  return t('common.unexpected')
}
