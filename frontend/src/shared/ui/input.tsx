import type { InputHTMLAttributes, TextareaHTMLAttributes } from 'react'

import { cn } from '@/shared/lib/cn'

/** Champs du design de référence : bordure #CBD5E1, rayon 10px, halo bleu au focus. */
/** Sans largeur : `w-full` est ajouté par Input/Textarea, les listes déroulantes gardent leur largeur naturelle. */
export const fieldBase =
  'rounded-[10px] border border-input bg-surface px-3 text-[15px] text-foreground placeholder:text-muted-foreground ' +
  'focus:border-accent focus:outline-3 focus:outline-blue-600/35 focus-visible:outline-3 focus-visible:outline-blue-600/35 ' +
  'aria-[invalid=true]:border-danger'

export function Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(fieldBase, 'min-h-11 w-full py-2', className)} {...props} />
}

export function Textarea({ className, ...props }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea className={cn(fieldBase, 'min-h-28 w-full resize-y py-2.5', className)} {...props} />
}
