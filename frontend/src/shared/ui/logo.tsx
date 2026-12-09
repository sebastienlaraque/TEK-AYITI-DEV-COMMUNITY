import { cn } from '@/shared/lib/cn'

/**
 * Logo officiel TEK-AYITI DevCommunity (artwork fourni, fond rendu transparent).
 * Conçu pour les fonds sombres (barre navy, panneau de connexion, bandeau d'accueil).
 * `size` = hauteur en pixels. Le paramètre `tone` est conservé pour compatibilité (l'artwork est unique).
 */
const HORIZONTAL_RATIO = 847 / 188
const FULL_RATIO = 949 / 590
const ALT = 'TEK-AYITI DevCommunity'

export function Logo({ size = 36, className }: { size?: number; tone?: 'dark' | 'light'; tagline?: boolean; className?: string }) {
  return (
    <img src="/brand/logo-horizontal.png" alt={ALT} width={Math.round(size * HORIZONTAL_RATIO)} height={size}
      style={{ height: size, width: 'auto' }} className={cn('select-none', className)} />
  )
}

export function LogoStacked({ size = 120, className }: { size?: number; tone?: 'dark' | 'light'; className?: string }) {
  return (
    <img src="/brand/logo-full.png" alt={ALT} width={Math.round(size * FULL_RATIO)} height={size}
      style={{ height: size, width: 'auto' }} className={cn('select-none', className)} />
  )
}

/** Marque seule (T + montagne) en SVG, pour les petits usages et le favicon. */
export function LogoMark({ size = 36, tone = 'dark' }: { size?: number; tone?: 'dark' | 'light' }) {
  const peak = tone === 'dark' ? '#FFFFFF' : '#0B1F3B'
  const shade = tone === 'dark' ? '#CBD5E1' : '#1E3A5F'
  return (
    <svg width={size} height={size * 0.875} viewBox="0 0 64 56" aria-hidden focusable="false" className="shrink-0">
      <defs>
        <linearGradient id="tek-mark-t" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#3B82F6" />
          <stop offset="1" stopColor="#1D4ED8" />
        </linearGradient>
      </defs>
      <polygon points="6,4 50,4 46,15 2,15" fill="url(#tek-mark-t)" />
      <polygon points="17,15 30,15 17,52 4,52" fill="url(#tek-mark-t)" />
      <polygon points="24,48 43,14 62,48" fill={peak} />
      <polygon points="43,14 62,48 50,48 41,30" fill={shade} />
      <polyline points="22,54 34,43 41,49 49,40 62,54" fill="none" stroke="#2563EB" strokeWidth="3.5"
        strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  )
}
