/** Formats d'affichage (dates, durées) selon la langue de l'interface. */

export function formatDate(value: string | Date | null | undefined, lng: string, withTime = false): string {
  if (!value) return '—'
  const d = typeof value === 'string' ? new Date(value) : value
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleString(lng, withTime ? { dateStyle: 'medium', timeStyle: 'short' } : { dateStyle: 'medium' })
}

export function formatDuration(seconds: number): string {
  const s = Math.max(0, Math.round(seconds))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  if (h) return `${h} h ${String(m).padStart(2, '0')}`
  if (m) return `${m} min`
  return `${s} s`
}

/** « il y a 5 min » ; null si la date est absente. */
export function timeAgo(value: string | null | undefined, lng: string, now: number = Date.now()): string | null {
  if (!value) return null
  const diff = (new Date(value).getTime() - now) / 1000
  const rtf = new Intl.RelativeTimeFormat(lng === 'ht' ? 'fr' : lng, { numeric: 'auto' })
  const abs = Math.abs(diff)
  if (abs < 60) return rtf.format(Math.round(diff), 'second')
  if (abs < 3600) return rtf.format(Math.round(diff / 60), 'minute')
  if (abs < 86400) return rtf.format(Math.round(diff / 3600), 'hour')
  return rtf.format(Math.round(diff / 86400), 'day')
}

export function minutesSince(value: string | null | undefined, now: number = Date.now()): number | null {
  if (!value) return null
  return Math.floor((now - new Date(value).getTime()) / 60000)
}
