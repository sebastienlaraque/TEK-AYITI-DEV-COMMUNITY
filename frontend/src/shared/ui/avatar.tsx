import { useState } from 'react'

import { cn } from '@/shared/lib/cn'

function initialsOf(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  return ((parts[0]?.[0] ?? '') + (parts.length > 1 ? (parts[parts.length - 1]?.[0] ?? '') : '')).toUpperCase() || '?'
}

const sizes = { sm: 'size-8 text-xs', md: 'size-10 text-sm', lg: 'size-16 text-xl', xl: 'size-24 text-3xl' }

/** Couleur stable dérivée du nom (palette du design de référence). */
const PALETTE = ['#2563EB', '#0B1F3B', '#10B981', '#7C3AED', '#DB2777', '#D97706', '#0891B2', '#4F46E5']
function colorOf(name: string): string {
  return PALETTE[[...name].reduce((sum, ch) => sum + ch.charCodeAt(0), 0) % PALETTE.length] ?? PALETTE[0]!
}

/** Photo de profil (servie par l'API, ré-encodée) ou initiales. */
export function Avatar({ userId, name, version = 0, size = 'md', className }: {
  userId?: string | null
  name: string
  version?: number
  size?: keyof typeof sizes
  className?: string
}) {
  const [failed, setFailed] = useState(false)
  const showImage = !!userId && version > 0 && !failed
  return (
    <span aria-hidden style={{ background: colorOf(name) }} className={cn('grid shrink-0 place-items-center overflow-hidden rounded-full font-bold tracking-wide text-white', sizes[size], className)}>
      {showImage ? (
        <img src={`/api/v1/users/${userId}/avatar/?v=${version}`} alt="" className="size-full object-cover" onError={() => setFailed(true)} />
      ) : (
        initialsOf(name)
      )}
    </span>
  )
}
