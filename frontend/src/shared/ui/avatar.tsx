import { useState } from 'react'

import { cn } from '@/shared/lib/cn'

function initialsOf(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  return ((parts[0]?.[0] ?? '') + (parts.length > 1 ? (parts[parts.length - 1]?.[0] ?? '') : '')).toUpperCase() || '?'
}

const sizes = { sm: 'size-8 text-xs', md: 'size-10 text-sm', lg: 'size-16 text-xl', xl: 'size-24 text-3xl' }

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
    <span aria-hidden className={cn('grid shrink-0 place-items-center overflow-hidden rounded-full bg-accent font-bold text-accent-foreground', sizes[size], className)}>
      {showImage ? (
        <img src={`/api/v1/users/${userId}/avatar/?v=${version}`} alt="" className="size-full object-cover" onError={() => setFailed(true)} />
      ) : (
        initialsOf(name)
      )}
    </span>
  )
}
