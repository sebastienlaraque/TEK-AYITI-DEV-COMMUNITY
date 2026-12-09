import { Lock, MessageSquare, RotateCcw } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'

import { errorMessage } from '@/shared/lib/error-message'
import { formatDuration, minutesSince, timeAgo } from '@/shared/lib/format'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { Card } from '@/shared/ui/card'
import { Badge, PageHeader } from '@/shared/ui/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'

import type { LiveStudent } from '../../application/ports'
import { ScoreBadge } from '../components'
import { useLive, useReopen } from '../hooks'

const IDLE_MINUTES = 10

function Activity({ s }: { s: LiveStudent }) {
  const { t, i18n } = useTranslation()
  const idle = minutesSince(s.editedAt)
  if (s.locked) return <Badge><Lock className="size-3.5" aria-hidden />{t('live.locked')}</Badge>
  if (idle === null) return <Badge>{t('live.notStarted')}</Badge>
  if (idle >= IDLE_MINUTES) return <Badge tone="warning">{t('live.idle', { when: timeAgo(s.editedAt, i18n.language) })}</Badge>
  return <Badge tone="success">{t('live.active', { when: timeAgo(s.editedAt, i18n.language) })}</Badge>
}

export function LivePage() {
  const { t } = useTranslation()
  const { id = '' } = useParams()
  const live = useLive(id)
  const reopen = useReopen(id)
  const [selected, setSelected] = useState<string | null>(null)
  if (live.isPending) return <LoadingState />
  if (live.isError) return <ErrorState message={errorMessage(live.error, t)} onRetry={() => void live.refetch()} />
  const { exercise, students } = live.data
  const current = students.find((s) => s.studentId === selected) ?? students[0]
  return (
    <div className="space-y-6">
      <Link to={`/gestion/exercices/${exercise.id}`} className="text-sm font-semibold text-accent">← {exercise.title}</Link>
      <PageHeader title={t('live.title')} intro={t('live.intro', { count: students.length })} />
      {reopen.isSuccess && <Alert tone="success">{t('exercises.reopened')}</Alert>}
      {reopen.isError && <Alert tone="error">{errorMessage(reopen.error, t)}</Alert>}
      {students.length === 0 ? <EmptyState title={t('live.empty')} /> : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,22rem)_1fr]">
          <ul className="space-y-2" aria-label={t('live.students')}>
            {students.map((s) => (
              <li key={s.studentId}>
                <button
                  type="button"
                  onClick={() => setSelected(s.studentId)}
                  aria-pressed={current?.studentId === s.studentId}
                  className="w-full rounded-card border border-border bg-surface p-3 text-left transition-colors hover:border-accent aria-pressed:border-accent aria-pressed:bg-accent/5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold">{s.studentName}</span>
                    <ScoreBadge score={s.bestScore} />
                  </div>
                  <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                    <Activity s={s} />
                    {s.lastRunTotal !== null && <span>{t('live.lastRun', { passed: s.lastRunPassed ?? 0, total: s.lastRunTotal })}</span>}
                    <span>{t('live.runs', { count: s.runsCount })}</span>
                  </div>
                </button>
              </li>
            ))}
          </ul>
          {current && (
            <Card className="min-w-0 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-bold">{current.studentName}</h2>
                  <p className="text-xs text-muted-foreground">
                    {current.studentEmail} · {t('learning.time')} {formatDuration(current.timeSpentSeconds)} · {t('exercises.attempts', { used: current.attempts, allowed: current.attemptsAllowed })}
                  </p>
                </div>
                <div className="flex gap-2">
                  <Button asChild size="sm" variant="outline">
                    <Link to={`/messages/${exercise.id}?etudiant=${current.studentId}`}><MessageSquare className="size-4" aria-hidden />{t('messages.write')}</Link>
                  </Button>
                  {(current.locked || current.attempts >= current.attemptsAllowed) && (
                    <Button size="sm" variant="outline" loading={reopen.isPending} onClick={() => reopen.mutate(current.studentId)}>
                      <RotateCcw className="size-4" aria-hidden />{t('exercises.reopen')}
                    </Button>
                  )}
                </div>
              </div>
              <pre aria-label={t('live.code')} className="max-h-[60vh] overflow-auto rounded-lg bg-[#0B1F3B] p-4 font-mono text-xs text-slate-100">
                {current.code || exercise.starterCode || ' '}
              </pre>
            </Card>
          )}
        </div>
      )}
    </div>
  )
}
