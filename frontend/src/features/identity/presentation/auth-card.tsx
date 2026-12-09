import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { Logo } from '@/shared/ui/logo'

/**
 * Écran d'authentification du design de référence : fond navy dégradé, carte en deux colonnes
 * (argumentaire à gauche, formulaire à droite) ; une seule colonne sur mobile.
 */
export function AuthCard({ title, subtitle, children, footer }: { title: string; subtitle?: string; children: ReactNode; footer?: ReactNode }) {
  const { t } = useTranslation()
  return (
    <div className="grid min-h-dvh place-items-center bg-[radial-gradient(1200px_500px_at_80%_-10%,rgba(37,99,235,.35),transparent_60%),linear-gradient(160deg,#0B1F3B_0%,#12305C_100%)] px-4 py-6">
      <div className="grid w-full max-w-[880px] overflow-hidden rounded-[18px] shadow-[0_24px_70px_rgba(0,0,0,.45)] md:grid-cols-2">
        <aside className="flex flex-col gap-4 border-b-[3px] border-brand-blue bg-[linear-gradient(170deg,#0E2748_0%,#0B1F3B_100%)] p-6 text-white md:border-b-0 md:border-r-[3px] md:px-8 md:py-9">
          <Link to="/" className="self-start rounded-md no-underline">
            <Logo tone="dark" size={44} tagline />
          </Link>
          <p className="mt-2.5 text-[1.45rem] font-extrabold leading-tight">
            {t('shell.authTitle')} <span className="text-brand-blue-soft">{t('shell.authAccent')}</span>
          </p>
          <ul className="hidden flex-col gap-2.5 text-[0.9rem] text-slate-300 md:flex">
            {(['authPoint1', 'authPoint2', 'authPoint3'] as const).map((k) => (
              <li key={k}>
                <span aria-hidden className="mr-2.5 font-bold text-brand-blue-soft">✓</span>
                {t(`shell.${k}`)}
              </li>
            ))}
          </ul>
          <p className="mt-auto hidden text-[0.9rem] italic text-brand-blue-soft md:block">{t('shell.authMotto')}</p>
        </aside>
        <main id="contenu" className="bg-surface p-6 md:px-8 md:py-9">
          <h1 className="text-[1.6rem] font-extrabold">{title}</h1>
          {subtitle && <p className="mb-5 text-muted-foreground">{subtitle}</p>}
          {children}
          {footer && <div className="mt-5 text-center text-sm text-muted-foreground">{footer}</div>}
        </main>
      </div>
    </div>
  )
}
