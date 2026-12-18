import { Clock } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { cn } from '@/shared/lib/cn'
import { errorMessage } from '@/shared/lib/error-message'
import { Card } from '@/shared/ui/card'
import { Input } from '@/shared/ui/input'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'
import { pageTitleClass } from '@/shared/ui/page-header'

import { PROGRESS_FILTERS, progressOf, progressSummary, type CatalogEntry, type ProgressFilter } from '../../domain/exercise'
import { DifficultyBadge, ScoreBadge } from '../components'
import { useCatalog } from '../hooks'

const DOT = { todo: 'bg-input', doing: 'bg-sun', solved: 'bg-success' } as const

/** En-tête de liste sur le modèle classroom : compteurs, progression globale et filtres d'avancement. */
function ProgressBar({ items, filter, onFilter }: { items: CatalogEntry[]; filter: ProgressFilter; onFilter: (f: ProgressFilter) => void }) {
  const { t } = useTranslation()
  const sum = progressSummary(items)
  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <span className="inline-flex items-center gap-1.5"><i aria-hidden className={cn('size-2.5 rounded-full', DOT.solved)} />{t('exercises.statSolved', { count: sum.solved })}</span>
        <span className="inline-flex items-center gap-1.5"><i aria-hidden className={cn('size-2.5 rounded-full', DOT.doing)} />{t('exercises.statDoing', { count: sum.doing })}</span>
        <span className="ml-auto flex min-w-48 flex-1 items-center gap-2 sm:max-w-xs">
          <span className="sr-only">{t('exercises.overall')}</span>
          <span className="h-2 flex-1 overflow-hidden rounded-full bg-surface-muted" role="progressbar" aria-label={t('exercises.overall')} aria-valuemin={0} aria-valuemax={100} aria-valuenow={sum.percent}>
            <span className="block h-full rounded-full bg-success transition-[width]" style={{ width: `${sum.percent}%` }} />
          </span>
          <b>{sum.percent}%</b>
        </span>
      </div>
      <div className="flex flex-wrap gap-2" role="group" aria-label={t('exercises.overall')}>
        {PROGRESS_FILTERS.map((f) => (
          <button
            key={f}
            type="button"
            aria-pressed={filter === f}
            onClick={() => onFilter(f)}
            className={cn('min-h-9 rounded-full border px-3 text-sm font-semibold transition-colors',
              filter === f ? 'border-brand-navy bg-brand-navy text-white dark:border-heading dark:bg-heading dark:text-background' : 'border-input bg-surface text-heading hover:border-heading')}
          >
            {t(`exercises.filters.${f}`)}
          </button>
        ))}
      </div>
    </Card>
  )
}

export function CatalogPage() {
  const { t } = useTranslation()
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState<ProgressFilter>('all')
  const catalog = useCatalog(search)
  const shown = catalog.data?.filter((e) => filter === 'all' || progressOf(e) === filter) ?? []
  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className={pageTitleClass}>{t('exercises.catalogTitle')}</h1>
        <p className="text-muted-foreground">{t('exercises.catalogIntro')}</p>
      </header>
      <Input type="search" aria-label={t('exercises.search')} placeholder={t('exercises.search')} value={search} onChange={(e) => setSearch(e.target.value)} />
      {catalog.isPending ? (
        <LoadingState />
      ) : catalog.isError ? (
        <ErrorState message={errorMessage(catalog.error, t)} onRetry={() => void catalog.refetch()} />
      ) : catalog.data.length === 0 ? (
        <EmptyState title={t('exercises.empty')} />
      ) : (
        <>
        <ProgressBar items={catalog.data} filter={filter} onFilter={setFilter} />
        {shown.length === 0 && <EmptyState title={t('exercises.noMatch')} />}
        <ul className="grid gap-4 md:grid-cols-2">
          {shown.map((e) => (
            <li key={e.id}>
              <Link to={`/exercices/${e.id}`} className="block h-full rounded-card">
                <Card className="flex h-full flex-col gap-3 transition-colors hover:border-accent">
                  <div className="flex items-start justify-between gap-3">
                    <h2 className="inline-flex items-center gap-2 font-bold"><i aria-hidden className={cn('size-2.5 shrink-0 rounded-full', DOT[progressOf(e)])} />{e.title}</h2>
                    <ScoreBadge score={e.bestScore} />
                  </div>
                  {e.shortDescription && <p className="text-sm text-muted-foreground">{e.shortDescription}</p>}
                  <div className="mt-auto flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                    <DifficultyBadge value={e.difficulty} />
                    <span>{e.bestScore === null ? t('exercises.notAttempted') : t('exercises.attempts', { used: e.attemptsUsed, allowed: e.maxAttempts })}</span>
                    {e.timeLimitMinutes && <span className="inline-flex items-center gap-1"><Clock className="size-3.5" aria-hidden />{t('exercises.timeLimit', { minutes: e.timeLimitMinutes })}</span>}
                    {(!e.isActive || e.status === 'archived') && <span className="rounded-full bg-surface-muted px-2 py-0.5">{e.status === 'archived' ? t('exercises.status.archived') : t('exercises.inactive')}</span>}
                  </div>
                </Card>
              </Link>
            </li>
          ))}
        </ul>
        </>
      )}
    </div>
  )
}
