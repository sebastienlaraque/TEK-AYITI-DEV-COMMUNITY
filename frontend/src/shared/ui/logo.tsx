import { cn } from '@/shared/lib/cn'

/**
 * Logo TEK-AYITI DevCommunity en SVG (design de référence) : le « T » bleu, la montagne et la ligne de crête,
 * séparés du texte « TEK-AYITI / DevCommunity » par un filet.
 * `tone="dark"` : sur fond navy (barre du haut, panneau de connexion) ; `tone="light"` : sur fond clair.
 */
export function LogoMark({ size = 36, tone = 'dark' }: { size?: number; tone?: 'dark' | 'light' }) {
  const peak = tone === 'dark' ? '#FFFFFF' : '#0B1F3B'
  const shade = tone === 'dark' ? '#CBD5E1' : '#1E3A5F'
  return (
    <svg width={size} height={size * 0.875} viewBox="0 0 64 56" aria-hidden focusable="false" className="shrink-0">
      <polygon points="6,4 50,4 46,15 2,15" fill="#2563EB" />
      <polygon points="17,15 30,15 17,52 4,52" fill="#2563EB" />
      <polygon points="24,48 43,14 62,48" fill={peak} />
      <polygon points="43,14 62,48 50,48 41,30" fill={shade} />
      <polyline points="22,54 34,43 41,49 49,40 62,54" fill="none" stroke="#2563EB" strokeWidth="3.5" strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  )
}

export function Logo({ tone = 'dark', size = 36, tagline = false, className }: { tone?: 'dark' | 'light'; size?: number; tagline?: boolean; className?: string }) {
  const dark = tone === 'dark'
  return (
    <span role="img" aria-label="TEK-AYITI DevCommunity" className={cn('inline-flex items-center gap-2.5', dark ? 'text-white' : 'text-brand-navy dark:text-white', className)}>
      <LogoMark size={size} tone={dark ? 'dark' : 'light'} />
      <span aria-hidden className="my-0.5 w-[1.5px] self-stretch bg-current opacity-55" />
      <span aria-hidden className="flex flex-col leading-[1.02]">
        <span className="text-[0.95rem] font-extrabold tracking-[0.01em] sm:text-[1.05rem]">TEK-AYITI</span>
        <span className="text-[0.85rem] font-semibold sm:text-[0.95rem]">
          Dev<span className={dark ? 'text-brand-blue-soft' : 'text-brand-blue dark:text-brand-blue-soft'}>Community</span>
        </span>
        {tagline && <span className="mt-1.5 text-[0.62rem] font-medium tracking-[0.18em] opacity-80">Learn Together. Build Together.</span>}
      </span>
    </span>
  )
}
