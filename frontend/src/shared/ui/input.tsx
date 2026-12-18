import type { InputHTMLAttributes, TextareaHTMLAttributes } from 'react'

import { cn } from '@/shared/lib/cn'

/** Champs « Atelier » : rayon 8px comme les boutons, halo bleu au focus, bordure rouge si invalide. */
/** Sans largeur : `w-full` est ajouté par Input/Textarea, les listes déroulantes gardent leur largeur naturelle. */
export const fieldBase =
  'rounded-lg border border-input bg-surface px-3 text-base text-foreground placeholder:text-muted-foreground ' +
  'focus:border-primary focus:outline-3 focus:outline-primary/30 focus-visible:outline-3 focus-visible:outline-primary/30 ' +
  'aria-[invalid=true]:border-danger'

export function Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(fieldBase, 'min-h-11 w-full py-2', className)} {...props} />
}

export function Textarea({ className, ...props }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea className={cn(fieldBase, 'min-h-28 w-full resize-y py-2.5', className)} {...props} />
}
