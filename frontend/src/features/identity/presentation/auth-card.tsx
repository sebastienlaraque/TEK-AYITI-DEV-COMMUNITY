import { Check } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { Logo } from '@/shared/ui/logo'

/**
 * Écran d'authentification en deux panneaux : à gauche le panneau encre (logo, promesse, trois points),
 * à droite le formulaire sur le fond de l'app. Sur mobile, un bandeau encre compact puis le formulaire.
 */
export function AuthCard({ title, subtitle, children, footer }: { title: string; subtitle?: string; children: ReactNode; footer?: ReactNode }) {
  const { t } = useTranslation()
  return (
    <div className="flex min-h-dvh flex-col md:grid md:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <aside className="flex flex-col gap-6 bg-sidebar px-5 py-4 text-white md:px-12 md:py-12">
        <Link to="/" className="self-start rounded-md no-underline">
          <Logo tone="dark" size={44} tagline />
        </Link>
        <div className="hidden max-w-md flex-1 flex-col justify-center gap-8 md:flex">
          <p className="font-display text-[2.6rem] font-bold leading-[1.05] tracking-[-0.025em] text-white">
            {t('shell.authTitle')} {t('shell.authAccent')}
          </p>
          <ul className="flex flex-col gap-3.5 text-sidebar-foreground">
            {(['authPoint1', 'authPoint2', 'authPoint3'] as const).map((k) => (
              <li key={k} className="flex items-start gap-3">
                <span aria-hidden className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-sun text-brand-navy"><Check className="size-3.5" strokeWidth={3} /></span>
                {t(`shell.${k}`)}
              </li>
            ))}
          </ul>
        </div>
        <p className="hidden text-sm text-sidebar-foreground md:block">{t('shell.authMotto')}</p>
      </aside>
      <main id="contenu" className="flex flex-1 justify-center px-5 py-8 md:items-center md:px-12 md:py-10">
        <div className="w-full max-w-[420px]">
          <h1 className="text-[2rem] font-bold">{title}</h1>
          {subtitle && <p className="mt-1.5 mb-7 text-muted-foreground">{subtitle}</p>}
          {!subtitle && <div className="mb-7" />}
          {children}
          {footer && <div className="mt-6 border-t border-border pt-5 text-center text-sm text-muted-foreground">{footer}</div>}
        </div>
      </main>
    </div>
  )
}
