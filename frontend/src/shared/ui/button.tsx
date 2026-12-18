import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import { Loader2 } from 'lucide-react'
import type { ButtonHTMLAttributes, Ref } from 'react'

import { cn } from '@/shared/lib/cn'

/**
 * Boutons « Atelier » : rayon 8px (plus serré que les surfaces de 12px, pour marquer la hiérarchie),
 * bleu signal pour l'action principale, contour neutre pour le reste. Cible tactile ≥ 44px.
 */
const buttonVariants = cva(
  'inline-flex select-none items-center justify-center gap-2 rounded-lg border text-[0.9375rem] font-semibold transition-[background-color,border-color,color] duration-150 ' +
    'cursor-pointer disabled:cursor-not-allowed disabled:opacity-55 min-h-11 px-4 py-2 no-underline [&>svg]:shrink-0',
  {
    variants: {
      variant: {
        primary: 'border-primary bg-primary text-primary-foreground hover:border-primary-hover hover:bg-primary-hover',
        accent: 'border-primary bg-primary text-primary-foreground hover:border-primary-hover hover:bg-primary-hover',
        success: 'border-success bg-success text-white hover:brightness-110 dark:text-background',
        outline: 'border-input bg-surface text-heading hover:border-heading',
        ghost: 'border-transparent bg-transparent text-heading hover:bg-surface-muted',
        /** Sur fond encre (barre latérale, bandeaux). */
        onDark: 'border-white/25 bg-transparent text-white hover:border-white/60 hover:bg-white/8',
        danger: 'border-danger bg-danger text-white hover:brightness-110 dark:text-background',
      },
      size: { sm: 'min-h-9 px-3 py-1 text-[0.8125rem]', md: '', lg: 'min-h-12 px-6 text-base', icon: 'size-11 px-0 py-0' },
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
