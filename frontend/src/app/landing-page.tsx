import { BookOpen, Check, Code2, Users } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate } from 'react-router-dom'

import { useCurrentUser } from '@/features/identity/presentation/hooks'
import { Button } from '@/shared/ui/button'

/** Exercice de démonstration, identique à celui du jeu de données de démo. */
const DEMO_CODE = [
  'def calculate_total(price, quantity):',
  '    """Prix total d\'un achat."""',
  '    if quantity < 0:',
  '        raise ValueError("quantité négative")',
  '    return round(price * quantity, 2)',
]
const DEMO_TESTS = ['test_total_simple', 'test_quantite_zero', 'test_quantite_negative']

/**
 * Fenêtre de code de la page d'accueil : le moment central du produit (écrire du code, voir les tests passer).
 * Les tests s'allument un par un au chargement ; sans animation si l'utilisateur la refuse.
 */
function CodeWindow() {
  const { t } = useTranslation()
  return (
    <figure className="overflow-hidden rounded-card border border-white/10 bg-[#071426] text-[0.85rem] shadow-float">
      <div className="flex items-center gap-2 border-b border-white/10 px-4 py-2.5">
        <span className="flex gap-1.5" aria-hidden>
          <span className="size-2.5 rounded-full bg-white/20" />
          <span className="size-2.5 rounded-full bg-white/20" />
          <span className="size-2.5 rounded-full bg-white/20" />
        </span>
        <span className="font-mono text-xs text-sidebar-foreground">achat.py</span>
      </div>
      <pre aria-label="achat.py" className="overflow-x-auto px-4 py-4 leading-relaxed text-[#dfe6f0]">
        {DEMO_CODE.map((line, i) => (
          <div key={i} className="flex gap-4">
            <span aria-hidden className="w-4 shrink-0 select-none text-right text-white/30">{i + 1}</span>
            <code>{line}</code>
          </div>
        ))}
      </pre>
      <ul className="space-y-1.5 border-t border-white/10 px-4 py-3.5">
        {DEMO_TESTS.map((name, i) => (
          <li key={name} className="tek-reveal flex items-center gap-2.5 font-mono text-xs text-[#dfe6f0]" style={{ animationDelay: `${600 + i * 450}ms` }}>
            <span className="grid size-4 place-items-center rounded-full bg-[#45d19c] text-[#071426]"><Check className="size-3" strokeWidth={3} aria-hidden /></span>
            {name}
          </li>
        ))}
      </ul>
      <figcaption className="flex items-center justify-between gap-3 border-t border-white/10 bg-white/[0.03] px-4 py-2.5 text-xs text-sidebar-foreground">
        <span>{t('landing.demoCaption')}</span>
        <span className="tek-reveal font-semibold text-[#f5c431]" style={{ animationDelay: '2000ms' }}>{t('landing.demoPassed', { count: DEMO_TESTS.length })}</span>
      </figcaption>
    </figure>
  )
}

export function LandingPage() {
  const { t } = useTranslation()
  const { data: user } = useCurrentUser()
  if (user) return <Navigate to="/tableau-de-bord" replace />
  const features = [
    { icon: BookOpen, title: t('landing.f1'), text: t('landing.f1d') },
    { icon: Code2, title: t('landing.f2'), text: t('landing.f2d') },
    { icon: Users, title: t('landing.f3'), text: t('landing.f3d') },
  ]
  return (
    <div className="space-y-14 py-4 sm:py-8">
      <section className="grid items-center gap-10 lg:grid-cols-[1.05fr_1fr] lg:gap-14">
        <div className="space-y-6">
          <h1 className="text-[clamp(2.5rem,1.6rem+4vw,4.5rem)] font-bold leading-[1.02] tracking-[-0.03em]">{t('landing.title')}</h1>
          <p className="max-w-[52ch] text-lg text-muted-foreground">{t('landing.subtitle')}</p>
          <div className="flex flex-col gap-3 sm:flex-row">
            <Button asChild size="lg"><Link to="/inscription">{t('landing.cta')}</Link></Button>
            <Button asChild variant="outline" size="lg"><Link to="/connexion">{t('landing.ctaLogin')}</Link></Button>
          </div>
        </div>
        <CodeWindow />
      </section>
      <section className="grid gap-8 border-t border-border pt-10 md:grid-cols-3 md:gap-0 md:divide-x md:divide-border">
        {features.map(({ icon: Icon, title, text }) => (
          <div key={title} className="space-y-2 md:px-8 md:first:pl-0 md:last:pr-0">
            <Icon className="size-6 text-primary" aria-hidden />
            <h2 className="text-xl font-semibold">{title}</h2>
            <p className="text-muted-foreground">{text}</p>
          </div>
        ))}
      </section>
    </div>
  )
}
