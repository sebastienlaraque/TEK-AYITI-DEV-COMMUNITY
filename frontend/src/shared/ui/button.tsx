import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import { Loader2 } from 'lucide-react'
import type { ButtonHTMLAttributes, Ref } from 'react'

import { cn } from '@/shared/lib/cn'

/** Boutons du design de référence : rayon 10px, contour clair par défaut, bleu pour l'action principale. */
const buttonVariants = cva(
  'inline-flex items-center justify-center gap-1.5 rounded-[10px] border text-sm font-semibold transition-colors ' +
    'cursor-pointer disabled:cursor-not-allowed disabled:opacity-55 min-h-11 px-4 py-2 no-underline',
  {
    variants: {
      variant: {
        primary: 'border-primary bg-primary text-primary-foreground hover:border-primary-hover hover:bg-primary-hover',
        accent: 'border-primary bg-primary text-primary-foreground hover:border-primary-hover hover:bg-primary-hover',
        success: 'border-brand-green bg-brand-green text-white hover:border-emerald-600 hover:bg-emerald-600',
        outline: 'border-border bg-surface text-heading hover:border-accent hover:text-accent',
        ghost: 'border-transparent bg-transparent text-heading hover:bg-surface-muted',
        /** Sur fond navy (barre du haut, bandeaux). */
        onDark: 'border-white/30 bg-transparent text-white hover:border-white hover:bg-white/10',
        danger: 'border-red-600 bg-red-600 text-white hover:border-red-700 hover:bg-red-700',
      },
      size: { sm: 'min-h-9 px-3 py-1 text-xs', md: '', lg: 'min-h-12 px-6 text-base', icon: 'size-11 px-0 py-0' },
    },
    defaultVariants: { variant: 'primary', size: 'md' },
  },
)

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof buttonVariants> {
  asChild?: boolean
  loading?: boolean
  ref?: Ref<HTMLButtonElement>
}

export function Button({ className, variant, size, asChild, loading, children, disabled, ...props }: ButtonProps) {
  const classes = cn(buttonVariants({ variant, size }), className)
  if (asChild) {
    // Slot exige un seul enfant : pas d'indicateur de chargement sur un lien stylé en bouton.
    return (
      <Slot className={classes} {...props}>
        {children}
      </Slot>
    )
  }
  return (
    <button className={classes} disabled={disabled || loading} aria-busy={loading || undefined} {...props}>
      {loading && <Loader2 className="size-4 animate-spin" aria-hidden />}
      {children}
    </button>
  )
}
