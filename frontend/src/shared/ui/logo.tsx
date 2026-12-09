import { useId } from 'react'

import { cn } from '@/shared/lib/cn'

/**
 * Logo officiel TEK-AYITI DevCommunity, en SVG vectoriel (d'après les chartes fournies).
 * Marque « TA » : un T bleu en dégradé + une montagne (blanche sur fond sombre, bleu marine sur fond clair)
 * avec une crête bleue. Deux agencements : `Logo` (horizontal) et `LogoStacked` (empilé, avec slogan).
 */
export function LogoMark({ size = 36, tone = 'dark' }: { size?: number; tone?: 'dark' | 'light' }) {
  const id = useId().replace(/[:]/g, '')
  const peak = tone === 'dark' ? '#FFFFFF' : '#0B1F3B'
  const shade = tone === 'dark' ? '#CBD5E1' : '#1E3A5F'
  return (
    <svg width={size} height={size * 0.875} viewBox="0 0 64 56" aria-hidden focusable="false" className="shrink-0">
      <defs>
        <linearGradient id={`tek-t-${id}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#3B82F6" />
          <stop offset="1" stopColor="#1D4ED8" />
        </linearGradient>
      </defs>
      {/* « T » bleu en dégradé (barre supérieure + jambe) */}
      <polygon points="6,4 50,4 46,15 2,15" fill={`url(#tek-t-${id})`} />
      <polygon points="17,15 30,15 17,52 4,52" fill={`url(#tek-t-${id})`} />
      {/* montagne (sommet principal) */}
      <polygon points="24,48 43,14 62,48" fill={peak} />
      <polygon points="43,14 62,48 50,48 41,30" fill={shade} />
      {/* crête bleue */}
      <polyline points="22,54 34,43 41,49 49,40 62,54" fill="none" stroke="#2563EB" strokeWidth="3.5"
        strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  )
}

function WordMark({ dark, size = 'text-[1.05rem]' }: { dark: boolean; size?: string }) {
  return (
    <span aria-hidden className="flex flex-col leading-[1.02]">
      <span className={cn('font-extrabold tracking-[0.01em]', size)}>TEK-AYITI</span>
      <span className="text-[0.9em] font-semibold leading-none">
        Dev<span className={dark ? 'text-brand-blue-soft' : 'text-brand-blue dark:text-brand-blue-soft'}>Community</span>
      </span>
    </span>
  )
}

/** Agencement horizontal : marque | mot-symbole (barre du haut, bandeaux). */
export function Logo({ tone = 'dark', size = 36, tagline = false, className }: { tone?: 'dark' | 'light'; size?: number; tagline?: boolean; className?: string }) {
  const dark = tone === 'dark'
  return (
    <span role="img" aria-label="TEK-AYITI DevCommunity" className={cn('inline-flex items-center gap-2.5', dark ? 'text-white' : 'text-brand-navy dark:text-white', className)}>
      <LogoMark size={size} tone={dark ? 'dark' : 'light'} />
      <span aria-hidden className="my-0.5 w-[1.5px] self-stretch bg-current opacity-55" />
      <span className="flex flex-col">
        <WordMark dark={dark} />
        {tagline && <span aria-hidden className="mt-1.5 text-[0.62rem] font-medium tracking-[0.18em] opacity-80">Learn Together. Build Together.</span>}
      </span>
    </span>
  )
}

/** Agencement empilé (version complète) : marque centrée, mot-symbole sur deux lignes, slogan souligné de bleu. */
export function LogoStacked({ tone = 'dark', size = 96, className }: { tone?: 'dark' | 'light'; size?: number; className?: string }) {
  const dark = tone === 'dark'
  return (
    <span role="img" aria-label="TEK-AYITI DevCommunity — Learn Together. Build Together." className={cn('inline-flex flex-col items-center gap-2 text-center', dark ? 'text-white' : 'text-brand-navy dark:text-white', className)}>
      <LogoMark size={size} tone={dark ? 'dark' : 'light'} />
      <span aria-hidden className="flex flex-col items-center leading-[1]">
        <span className="font-extrabold tracking-[0.02em]" style={{ fontSize: size * 0.3 }}>TEK-AYITI</span>
        <span className="font-bold" style={{ fontSize: size * 0.24 }}>
          Dev<span className={dark ? 'text-brand-blue-soft' : 'text-brand-blue dark:text-brand-blue-soft'}>Community</span>
        </span>
      </span>
      <span aria-hidden className="flex w-full items-center gap-2 opacity-90">
        <span className="h-px flex-1 bg-brand-blue" />
        <span className="font-medium tracking-[0.12em] text-brand-blue-soft" style={{ fontSize: size * 0.085 }}>Learn Together. Build Together.</span>
        <span className="h-px flex-1 bg-brand-blue" />
      </span>
    </span>
  )
}
