import type { HTMLAttributes } from 'react'

import { cn } from '@/shared/lib/cn'

/** Surface plate : bordure fine, sans ombre. L'ombre est réservée à ce qui flotte (menus, dialogues). */
export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn('rounded-card border border-border bg-surface p-5', className)} {...props} />
}

/** Variante cliquable (dans un lien) : la bordure fonce et une ombre légère apparaît au survol et au focus. */
export const interactiveCard =
  'transition-[border-color,box-shadow] duration-150 group-hover:border-input group-hover:shadow-card-hover group-focus-visible:border-primary'

export function CardTitle({ className, ...props }: HTMLAttributes<HTMLHeadingElement>) {
  return <h2 className={cn('text-lg font-semibold text-heading', className)} {...props} />
}
