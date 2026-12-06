import { cn } from '@/shared/lib/cn'

/**
 * Logo officiel TEK-AYITI DevCommunity (fichiers dans public/brand, générés depuis docs/brand).
 * Deux variantes : texte bleu marine sur fond clair, texte blanc sur fond sombre (mode sombre ou bandeau).
 */
type Variant = 'horizontal' | 'full' | 'mark'

const SIZES: Record<Variant, { w: number; h: number }> = {
  horizontal: { w: 887, h: 300 },
  full: { w: 1000, h: 640 },
  mark: { w: 260, h: 300 },
}

export function Logo({ variant = 'horizontal', onDark = false, className }: { variant?: Variant; onDark?: boolean; className?: string }) {
  const file = variant === 'full' ? 'logo-full' : variant === 'mark' ? 'mark' : 'logo-horizontal'
  const { w, h } = SIZES[variant]
  const alt = 'TEK-AYITI DevCommunity'
  if (onDark) {
    return <img src={`/brand/${file}-on-dark.png`} width={w} height={h} alt={alt} className={cn('h-10 w-auto', className)} />
  }
  return (
    <>
      <img src={`/brand/${file}-on-light.png`} width={w} height={h} alt={alt} className={cn('h-10 w-auto dark:hidden', className)} />
      <img src={`/brand/${file}-on-dark.png`} width={w} height={h} alt={alt} className={cn('hidden h-10 w-auto dark:block', className)} />
    </>
  )
}
