import { ArrowUpRight, Code2 } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { Card } from '@/shared/ui/card'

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
        <Link to={`/exercices/${next.id}`} className="block rounded-card no-underline">
          <Card className="flex h-full flex-col gap-2 border-t-[3px] border-t-brand-blue transition-[transform,box-shadow] duration-150 hover:-translate-y-0.5 hover:shadow-card-hover">
            <span className="text-xs font-semibold uppercase tracking-[0.08em] text-accent">
              {progressOf(next) === 'doing' ? t('dashboard.resume') : t('dashboard.upNext')}
            </span>
            <h2 className="inline-flex items-center gap-2 text-lg font-extrabold"><Code2 className="size-5" aria-hidden />{next.title}</h2>
            {next.shortDescription && <p className="text-sm text-muted-foreground">{next.shortDescription}</p>}
            <span className="mt-auto inline-flex items-center gap-1 text-sm font-semibold text-accent">{t('dashboard.continue')}<ArrowUpRight className="size-4" aria-hidden /></span>
          </Card>
        </Link>
      ) : (
        <Card className="flex items-center border-t-[3px] border-t-emerald-500"><p className="font-bold">{t('dashboard.allSolved')}</p></Card>
      )}
      <Link to="/exercices" className="block rounded-card no-underline">
        <Card className="flex h-full flex-col gap-3 border-t-[3px] border-t-emerald-500">
          <span className="text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground">{t('exercises.overall')}</span>
          <b className="text-3xl font-extrabold">{sum.percent}%</b>
          <span className="h-2 overflow-hidden rounded-full bg-surface-muted" aria-hidden>
            <span className="block h-full rounded-full bg-emerald-500" style={{ width: `${sum.percent}%` }} />
          </span>
          <span className="text-sm text-muted-foreground">{t('exercises.statSolved', { count: sum.solved })} · {t('exercises.statDoing', { count: sum.doing })}</span>
        </Card>
      </Link>
    </div>
  )
}
