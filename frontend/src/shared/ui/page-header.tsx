import type { ReactNode } from 'react'

import { fieldBase } from './input'

/** Taille unique des titres de page (h1), partagée par PageHeader et les en-têtes sur mesure. */
export const pageTitleClass = 'text-[clamp(1.75rem,1.4rem+1.2vw,2.35rem)] font-bold'

/**
 * En-tête de page : grand titre en Bricolage, introduction limitée à ~65 caractères par ligne,
 * actions alignées sur la ligne de base du titre. Un filet sépare l'en-tête du contenu.
 */
export function PageHeader({ title, intro, actions }: { title: string; intro?: string; actions?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-x-6 gap-y-3 border-b border-border pb-5">
      <div className="min-w-0 max-w-[65ch] space-y-1.5">
        <h1 className={pageTitleClass}>{title}</h1>
        {intro && <p className="text-muted-foreground">{intro}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  )
}

/** Petit titre de section (casse normale, pas de capitales espacées). */
export function SectionLabel({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <p className={`text-sm font-semibold text-muted-foreground ${className}`}>{children}</p>
}

/** Pastilles : fond teinté du jeton sémantique, texte de la même famille (AA dans les deux thèmes). */
export function Badge({ children, tone = 'muted' }: { children: ReactNode; tone?: 'muted' | 'accent' | 'success' | 'danger' | 'warning' | 'neutral' }) {
  const cls = {
    muted: 'bg-surface-muted text-muted-foreground',
    accent: 'bg-accent-surface text-accent',
    neutral: 'bg-surface-muted text-heading',
    success: 'bg-success-surface text-success',
    danger: 'bg-danger-surface text-danger',
    warning: 'bg-warning-surface text-warning',
  }[tone]
  return <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2.5 py-0.5 text-[0.8rem] font-semibold ${cls}`}>{children}</span>
}

/** Indicateur chiffré : grand nombre en Bricolage, libellé en dessous. */
export function Stat({ label, value, tone }: { label: string; value: ReactNode; tone?: 'green' | 'amber' | 'red' | 'muted' }) {
  const color = { green: 'text-success', amber: 'text-warning', red: 'text-danger', muted: 'text-muted-foreground' }[tone ?? 'muted']
  return (
    <div className="flex flex-col-reverse gap-1 rounded-card border border-border bg-surface p-5">
      <p className="text-sm text-muted-foreground">{label}</p>
      <p className={`font-display text-[2.25rem] font-bold leading-none tabular-nums ${tone ? color : 'text-heading'}`}>{value}</p>
    </div>
  )
}

export function ProgressBar({ value, label }: { value: number; label: string }) {
  const v = Math.max(0, Math.min(100, Math.round(value)))
  return (
    <div role="progressbar" aria-label={label} aria-valuenow={v} aria-valuemin={0} aria-valuemax={100} className="h-2 w-full overflow-hidden rounded-full bg-track">
      <div className="h-full rounded-full bg-success transition-[width] duration-300" style={{ width: `${v}%` }} />
    </div>
  )
}

/** Anneau de progression (bandeau d'accueil, progression). */
export function ProgressRing({ value, size = 76, stroke = 8, label, onDark = false }: { value: number; size?: number; stroke?: number; label?: string; onDark?: boolean }) {
  const v = Math.max(0, Math.min(100, value || 0))
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label={label ?? `${Math.round(v)} %`} className="shrink-0">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={onDark ? 'rgba(255,255,255,.18)' : 'var(--track)'} strokeWidth={stroke} />
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={onDark ? 'var(--sun)' : 'var(--success)'} strokeWidth={stroke} strokeLinecap="round"
        strokeDasharray={`${(v / 100) * c} ${c}`} transform={`rotate(-90 ${size / 2} ${size / 2})`} />
      <text x="50%" y="50%" dominantBaseline="central" textAnchor="middle" className={`font-display text-lg font-bold ${onDark ? 'fill-white' : 'fill-heading'}`}>
        {Math.round(v)}%
      </text>
    </svg>
  )
}

export const selectClass = `${fieldBase} min-h-11 py-2`
