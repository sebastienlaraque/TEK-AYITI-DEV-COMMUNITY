import { Clock } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { errorMessage } from '@/shared/lib/error-message'
import { Card } from '@/shared/ui/card'
import { Input } from '@/shared/ui/input'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'

import { DifficultyBadge, ScoreBadge } from '../components'
import { useCatalog } from '../hooks'

export function CatalogPage() {
  const { t } = useTranslation()
  const [search, setSearch] = useState('')
  const catalog = useCatalog(search)
  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-2xl font-extrabold">{t('exercises.catalogTitle')}</h1>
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
        <ul className="grid gap-4 md:grid-cols-2">
          {catalog.data.map((e) => (
            <li key={e.id}>
              <Link to={`/exercices/${e.id}`} className="block h-full rounded-card">
                <Card className="flex h-full flex-col gap-3 transition-colors hover:border-accent">
                  <div className="flex items-start justify-between gap-3">
                    <h2 className="font-bold">{e.title}</h2>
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
      )}
    </div>
  )
}
