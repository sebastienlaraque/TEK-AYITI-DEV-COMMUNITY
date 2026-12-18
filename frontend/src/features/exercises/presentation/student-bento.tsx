import { ArrowRight, CheckCircle2, Code2 } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { Card, interactiveCard } from '@/shared/ui/card'
import { ProgressBar } from '@/shared/ui/page-header'

import { progressOf, progressSummary } from '../domain/exercise'
import { useCatalog } from './hooks'

/**
 * Cartes « bento » de l'accueil étudiant (modèle classroom) : reprendre l'exercice en cours et
 * voir sa progression globale. Rien n'est affiché tant que le catalogue n'est pas chargé.
 */
export function StudentBento() {
  const { t } = useTranslation()
  const catalog = useCatalog('')
  if (!catalog.data || catalog.data.length === 0) return null
  const items = catalog.data
  const next = items.find((e) => progressOf(e) === 'doing') ?? items.find((e) => progressOf(e) === 'todo')
  const sum = progressSummary(items)
  return (
    <div className="grid gap-4 md:grid-cols-[2fr_1fr]">
      {next ? (
        // Panneau encre : l'exercice à reprendre est l'action principale de l'accueil.
        <Link to={`/exercices/${next.id}`} className="group flex flex-col gap-3 rounded-card bg-brand-navy p-6 text-white no-underline transition-colors hover:bg-brand-navy-2 dark:bg-surface-muted dark:hover:bg-surface">
          <span className="text-sm font-semibold text-[#f5c431]">
            {progressOf(next) === 'doing' ? t('dashboard.resume') : t('dashboard.upNext')}
          </span>
          <h2 className="inline-flex items-center gap-2.5 text-2xl font-semibold text-white"><Code2 className="size-6 shrink-0 text-brand-blue-soft" aria-hidden />{next.title}</h2>
          {next.shortDescription && <p className="text-sidebar-foreground">{next.shortDescription}</p>}
          <span className="mt-auto inline-flex min-h-11 items-center gap-2 self-start rounded-lg bg-white px-4 font-semibold text-brand-navy transition-colors group-hover:bg-sun">
            {t('dashboard.continue')}<ArrowRight className="size-4" aria-hidden />
          </span>
        </Link>
      ) : (
        <Card className="flex items-center gap-3"><CheckCircle2 className="size-6 text-success" aria-hidden /><p className="font-display text-xl font-semibold text-heading">{t('dashboard.allSolved')}</p></Card>
      )}
      <Link to="/exercices" className="group block rounded-card no-underline">
        <Card className={`flex h-full flex-col gap-3 ${interactiveCard}`}>
          <span className="text-sm font-semibold text-muted-foreground">{t('exercises.overall')}</span>
          <b className="font-display text-5xl font-bold leading-none text-heading tabular-nums">{sum.percent}%</b>
          <ProgressBar value={sum.percent} label={t('exercises.overall')} />
          <span className="mt-auto text-sm text-muted-foreground">{t('exercises.statSolved', { count: sum.solved })}, {t('exercises.statDoing', { count: sum.doing })}</span>
        </Card>
      </Link>
    </div>
  )
}
