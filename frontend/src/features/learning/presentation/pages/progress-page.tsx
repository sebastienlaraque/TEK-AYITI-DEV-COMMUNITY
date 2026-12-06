import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { DifficultyBadge, ScoreBadge } from '@/features/exercises/presentation/components'
import { errorMessage } from '@/shared/lib/error-message'
import { formatDate, formatDuration } from '@/shared/lib/format'
import { Card } from '@/shared/ui/card'
import { PageHeader, ProgressBar, Stat } from '@/shared/ui/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'

import type { ExerciseProgress, Summary } from '../../domain/learning'
import { StateBadge } from '../components'
import { useMyProgress } from '../hooks'

export function SummaryStats({ summary }: { summary: Summary }) {
  const { t } = useTranslation()
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <Stat label={t('learning.percent')} value={`${summary.percent} %`} />
        <Stat label={t('learning.done')} value={`${summary.done} / ${summary.total}`} />
        <Stat label={t('learning.points')} value={summary.points} />
        <Stat label={t('learning.average')} value={summary.averageBest === null ? '—' : `${summary.averageBest} %`} />
        <Stat label={t('learning.time')} value={formatDuration(summary.timeSpentSeconds)} />
      </div>
      <ProgressBar value={summary.percent} label={t('learning.percent')} />
    </div>
  )
}

export function ProgressTable({ items, linkTo }: { items: ExerciseProgress[]; linkTo?: (e: ExerciseProgress) => string }) {
  const { t, i18n } = useTranslation()
  if (!items.length) return <EmptyState title={t('exercises.empty')} />
  return (
    <Card className="overflow-x-auto p-0">
      <table className="w-full min-w-[640px] text-sm">
        <thead className="bg-surface-muted text-left text-xs uppercase tracking-wide text-muted-foreground">
          <tr>
            <th scope="col" className="px-4 py-3">{t('exercises.title')}</th>
            <th scope="col" className="px-4 py-3">{t('learning.stateLabel')}</th>
            <th scope="col" className="px-4 py-3">{t('exercises.best')}</th>
            <th scope="col" className="px-4 py-3">{t('learning.attempts')}</th>
            <th scope="col" className="px-4 py-3">{t('learning.time')}</th>
            <th scope="col" className="px-4 py-3">{t('learning.lastSubmission')}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {items.map((e) => (
            <tr key={e.exerciseId}>
              <td className="px-4 py-3">
                <div className="flex items-center gap-2">
                  {linkTo ? <Link className="font-semibold hover:text-accent" to={linkTo(e)}>{e.title}</Link> : <span className="font-semibold">{e.title}</span>}
                  <DifficultyBadge value={e.difficulty} />
                </div>
              </td>
              <td className="px-4 py-3"><StateBadge state={e.state} /></td>
              <td className="px-4 py-3"><ScoreBadge score={e.bestScore} /></td>
              <td className="px-4 py-3 tabular-nums">{e.attempts} / {e.maxAttempts}</td>
              <td className="px-4 py-3 tabular-nums">{formatDuration(e.timeSpentSeconds)}</td>
              <td className="px-4 py-3">{formatDate(e.lastSubmissionAt, i18n.language, true)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  )
}

export function ProgressPage() {
  const { t } = useTranslation()
  const progress = useMyProgress()
  if (progress.isPending) return <LoadingState />
  if (progress.isError) return <ErrorState message={errorMessage(progress.error, t)} onRetry={() => void progress.refetch()} />
  return (
    <div className="space-y-6">
      <PageHeader title={t('learning.progressTitle')} intro={t('learning.progressIntro')} />
      <SummaryStats summary={progress.data.summary} />
      <ProgressTable items={progress.data.exercises} linkTo={(e) => `/exercices/${e.exerciseId}`} />
    </div>
  )
}
