import type { InputHTMLAttributes, TextareaHTMLAttributes } from 'react'

import { cn } from '@/shared/lib/cn'

const base =
  'w-full rounded-lg border border-border bg-surface px-3 text-sm text-foreground placeholder:text-muted-foreground ' +
  'aria-[invalid=true]:border-danger focus-visible:border-ring'

export function Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(base, 'min-h-11', className)} {...props} />
}

export function Textarea({ className, ...props }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea className={cn(base, 'min-h-24 py-2', className)} {...props} />
}
