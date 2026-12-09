import { BookOpen, Code2, Users } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate } from 'react-router-dom'

import { useCurrentUser } from '@/features/identity/presentation/hooks'
import { Button } from '@/shared/ui/button'
import { Card } from '@/shared/ui/card'
import { LogoStacked } from '@/shared/ui/logo'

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
    <div className="space-y-6">
      <section className="relative overflow-hidden rounded-[18px] border-b-[3px] border-brand-blue bg-[radial-gradient(1200px_500px_at_80%_-10%,rgba(37,99,235,.35),transparent_60%),linear-gradient(135deg,#0B1F3B_0%,#143A6E_100%)] px-6 py-12 text-white shadow-[0_10px_30px_rgba(11,31,59,.18)] sm:px-10 sm:py-16">
        <div className="relative grid items-center gap-8 lg:grid-cols-[1fr_auto]">
          <div className="max-w-2xl space-y-5">
            <p className="text-xs font-medium tracking-[0.18em] text-brand-blue-soft">Learn Together. Build Together.</p>
            <h1 className="text-3xl font-extrabold leading-tight text-white sm:text-5xl">{t('landing.title')}</h1>
            <p className="text-base text-slate-300 sm:text-lg">{t('landing.subtitle')}</p>
            <div className="flex flex-col gap-3 sm:flex-row">
              <Button asChild size="lg"><Link to="/inscription">{t('landing.cta')}</Link></Button>
              <Button asChild variant="onDark" size="lg"><Link to="/connexion">{t('landing.ctaLogin')}</Link></Button>
            </div>
          </div>
          <div className="hidden lg:block"><LogoStacked size={176} /></div>
        </div>
      </section>
      <section className="grid gap-4 md:grid-cols-3">
        {features.map(({ icon: Icon, title, text }) => (
          <Card key={title} className="space-y-2.5 border-t-[3px] border-t-brand-blue">
            <span className="grid size-10 place-items-center rounded-[10px] bg-brand-blue text-white"><Icon className="size-5" aria-hidden /></span>
            <h2 className="text-lg font-bold">{title}</h2>
            <p className="text-sm text-muted-foreground">{text}</p>
          </Card>
        ))}
      </section>
    </div>
  )
}
