import { BookOpen, Code2, Users } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate } from 'react-router-dom'

import { useCurrentUser } from '@/features/identity/presentation/hooks'
import { Button } from '@/shared/ui/button'
import { Card } from '@/shared/ui/card'
import { Logo } from '@/shared/ui/logo'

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
    <div className="space-y-12">
      <section className="relative overflow-hidden rounded-3xl bg-brand-navy px-6 py-14 text-white sm:px-12 sm:py-20">
        <svg aria-hidden viewBox="0 0 800 200" className="pointer-events-none absolute inset-x-0 bottom-0 w-full opacity-40" preserveAspectRatio="none">
          <path d="M0 200 180 60l90 80 120-110 160 130 90-60 160 100v0Z" fill="#2563EB" />
        </svg>
        <div className="relative grid items-center gap-8 lg:grid-cols-[1fr_auto]">
        <div className="max-w-2xl space-y-5">
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-blue-300">Learn Together. Build Together.</p>
          <h1 className="text-3xl font-extrabold leading-tight tracking-tight sm:text-5xl">{t('landing.title')}</h1>
          <p className="text-base text-slate-200 sm:text-lg">{t('landing.subtitle')}</p>
          <div className="flex flex-col gap-3 sm:flex-row">
            <Button asChild variant="accent" size="lg"><Link to="/inscription">{t('landing.cta')}</Link></Button>
            <Button asChild size="lg" className="border border-white/40 bg-transparent text-white hover:bg-white/10">
              <Link to="/connexion">{t('landing.ctaLogin')}</Link>
            </Button>
          </div>
        </div>
        <Logo variant="full" onDark className="hidden h-56 lg:block" />
        </div>
      </section>
      <section className="grid gap-4 md:grid-cols-3">
        {features.map(({ icon: Icon, title, text }) => (
          <Card key={title} className="space-y-3">
            <span className="grid size-11 place-items-center rounded-xl bg-surface-muted"><Icon className="size-6 text-accent" aria-hidden /></span>
            <h2 className="text-lg font-bold">{title}</h2>
            <p className="text-sm text-muted-foreground">{text}</p>
          </Card>
        ))}
      </section>
    </div>
  )
}
