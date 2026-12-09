import type { ReactNode } from 'react'

import { fieldBase } from './input'

export function PageHeader({ title, intro, actions }: { title: string; intro?: string; actions?: ReactNode }) {
  return (
    <header className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div className="space-y-1">
        <h1 className="text-[1.6rem] font-extrabold leading-tight">{title}</h1>
        {intro && <p className="text-muted-foreground">{intro}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  )
}

/** Pastilles du design de référence (fond pastel, texte foncé). */
export function Badge({ children, tone = 'muted' }: { children: ReactNode; tone?: 'muted' | 'accent' | 'success' | 'danger' | 'warning' | 'neutral' }) {
  const cls = {
    muted: 'bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-200',
    accent: 'bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-200',
    neutral: 'bg-indigo-100 text-indigo-800 dark:bg-indigo-950 dark:text-indigo-200',
    success: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200',
    danger: 'bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200',
    warning: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200',
  }[tone]
  return <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-semibold ${cls}`}>{children}</span>
}

/** Indicateur chiffré : grand nombre navy, libellé gris en dessous. */
export function Stat({ label, value, tone }: { label: string; value: ReactNode; tone?: 'green' | 'amber' | 'red' | 'muted' }) {
  const color = { green: 'text-brand-green', amber: 'text-amber-600', red: 'text-red-600', muted: 'text-muted-foreground' }[tone ?? 'muted']
  return (
    <div className="flex flex-col-reverse rounded-card border border-border bg-surface p-5 shadow-card">
      <p className="text-sm text-muted-foreground">{label}</p>
      <p className={`text-[2rem] font-bold leading-tight tabular-nums ${tone ? color : 'text-heading'}`}>{value}</p>
    </div>
  )
}

export function ProgressBar({ value, label }: { value: number; label: string }) {
  const v = Math.max(0, Math.min(100, Math.round(value)))
  return (
    <div role="progressbar" aria-label={label} aria-valuenow={v} aria-valuemin={0} aria-valuemax={100} className="h-2 w-full overflow-hidden rounded-full bg-track">
      <div className="h-full rounded-full bg-brand-green transition-all duration-300" style={{ width: `${v}%` }} />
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
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--brand-success)" strokeWidth={stroke} strokeLinecap="round"
        strokeDasharray={`${(v / 100) * c} ${c}`} transform={`rotate(-90 ${size / 2} ${size / 2})`} />
      <text x="50%" y="50%" dominantBaseline="central" textAnchor="middle" className={`text-lg font-extrabold ${onDark ? 'fill-white' : 'fill-heading'}`}>
        {Math.round(v)}%
      </text>
    </svg>
  )
}

export const selectClass = `${fieldBase} min-h-11 w-auto py-2`
