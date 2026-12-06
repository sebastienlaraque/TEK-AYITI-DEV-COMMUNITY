import type { FieldValues, Path, UseFormSetError } from 'react-hook-form'

import { ApiError } from '@/shared/lib/http'

/** Reporte les erreurs de champ de l'API sur le formulaire. Renvoie true si au moins une a été placée. */
export function applyServerErrors<T extends FieldValues>(err: unknown, setError: UseFormSetError<T>, mapping: Record<string, Path<T>>): boolean {
  if (!(err instanceof ApiError)) return false
  let placed = false
  for (const [apiField, message] of Object.entries(err.fieldErrors())) {
    const field = mapping[apiField]
    if (field) {
      setError(field, { type: 'server', message })
      placed = true
    }
  }
  return placed
}
