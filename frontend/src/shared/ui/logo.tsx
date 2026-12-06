import { cn } from '@/shared/lib/cn'

/** Logo TA : monogramme et montagne (pics bleus, sommet enneigé). */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={cn('size-10', className)} role="img" aria-label="TEK-AYITI">
      <rect width="64" height="64" rx="14" fill="#0B1F3B" />
      <path d="M6 52 24 24l8 12 7-9 19 25Z" fill="#2563EB" />
      <path d="m24 24 4.5 7-4.5 2.5-4.5-2.5Z" fill="#F8FAFC" />
      <path d="m39 27 3.5 4.5-3.5 2-3-2Z" fill="#F8FAFC" opacity=".85" />
      <text x="32" y="19" fontFamily="Montserrat, Arial, sans-serif" fontSize="15" fontWeight="800" fill="#F8FAFC" textAnchor="middle">
        TA
      </text>
    </svg>
  )
}

export function Logo({ className }: { className?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-2.5', className)}>
      <LogoMark />
      <span className="leading-tight">
        <span className="block text-base font-extrabold tracking-tight">TEK-AYITI</span>
        <span className="block text-xs font-medium text-muted-foreground">DevCommunity</span>
      </span>
    </span>
  )
}
