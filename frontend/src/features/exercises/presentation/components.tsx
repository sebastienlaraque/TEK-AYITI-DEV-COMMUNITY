import { CheckCircle2, CircleAlert, XCircle } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { cn } from '@/shared/lib/cn'
import { Alert } from '@/shared/ui/alert'

import { localScore, scoreTone, type Difficulty, type GradedResult, type LocalRunResult, type PublicFileResult } from '../domain/exercise'

export function DifficultyBadge({ value }: { value: Difficulty }) {
  const { t } = useTranslation()
  const tone = { easy: 'bg-success-surface text-success', medium: 'bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200', hard: 'bg-danger-surface text-danger' }[value]
  return <span className={cn('rounded-full px-2 py-0.5 text-xs font-semibold', tone)}>{t(`exercises.difficulty.${value}`)}</span>
}

export function ScoreBadge({ score }: { score: number | null }) {
  const tone = scoreTone(score)
  const cls = { success: 'bg-success-surface text-success', warning: 'bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200', danger: 'bg-danger-surface text-danger', none: 'bg-surface-muted text-muted-foreground' }[tone]
  return <span className={cn('rounded-full px-2.5 py-0.5 text-sm font-bold tabular-nums', cls)}>{score === null ? '—' : `${score} %`}</span>
}

function Outcome({ outcome }: { outcome: string }) {
  const { t } = useTranslation()
  if (outcome === 'passed') return <span className="inline-flex items-center gap-1 text-success"><CheckCircle2 className="size-4" aria-hidden />{t('exercises.passed')}</span>
  if (outcome === 'failed') return <span className="inline-flex items-center gap-1 text-danger"><XCircle className="size-4" aria-hidden />{t('exercises.failed')}</span>
  return <span className="inline-flex items-center gap-1 text-danger"><CircleAlert className="size-4" aria-hidden />{t('exercises.error')}</span>
}

function FileResults({ files }: { files: PublicFileResult[] }) {
  const { t } = useTranslation()
  return (
    <div className="space-y-3">
      {files.map((f) => (
        <div key={f.name} className="rounded-lg border border-border">
          <p className="border-b border-border bg-surface-muted px-3 py-2 text-sm font-semibold">{f.name}</p>
          <ul className="divide-y divide-border text-sm">
            {f.tests.map((r, i) => (
              <li key={`${r.name}-${i}`} className="flex flex-col gap-1 px-3 py-2 sm:flex-row sm:items-start sm:justify-between">
                <code className="font-mono text-xs">{r.name}</code>
                <div className="text-right">
                  <Outcome outcome={r.outcome} />
                  {r.message && <p className="mt-0.5 max-w-md break-words font-mono text-xs text-muted-foreground">{r.message}</p>}
                </div>
              </li>
            ))}
          </ul>
          {f.tests.some((r) => r.outcome !== 'passed') && f.teacherMessage && (
            <p className="border-t border-border px-3 py-2 text-xs text-muted-foreground">💡 {f.teacherMessage}</p>
          )}
          {f.stdout && (
            <details className="border-t border-border px-3 py-2 text-xs">
              <summary className="cursor-pointer font-semibold">{t('exercises.output')}</summary>
              <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap font-mono">{f.stdout}</pre>
            </details>
          )}
        </div>
      ))}
    </div>
  )
}

export function LocalResultPanel({ result }: { result: LocalRunResult }) {
  const { t } = useTranslation()
  const ok = result.status === 'completed'
  const score = localScore(result)
  return (
    <section aria-live="polite" className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="text-sm font-bold">{t('exercises.localResult')}</h3>
        {score !== null && <ScoreBadge score={score} />}
      </div>
      {score !== null && <p className="text-xs text-muted-foreground">{t('exercises.localScoreHelp')}</p>}
      <Alert tone={ok && result.passed === result.total && result.total > 0 ? 'success' : ok ? 'info' : 'error'}>
        {t(`exercises.runStatus.${result.status}`)}
        {ok && result.total > 0 && <> — {result.passed} / {result.total}</>}
        {result.detail && <pre className="mt-1 whitespace-pre-wrap font-mono text-xs">{result.detail}</pre>}
      </Alert>
      <FileResults files={result.files} />
    </section>
  )
}

export function GradedResultPanel({ result }: { result: GradedResult }) {
  const { t } = useTranslation()
  return (
    <section aria-live="polite" className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-bold">{t('exercises.gradedResult')}</h3>
        <ScoreBadge score={result.score} />
      </div>
      {result.message && <Alert tone={result.score === 100 ? 'success' : 'info'}>{result.message}</Alert>}
      {result.error && (
        <Alert tone="error">
          {result.error.message}
          {result.error.detail && <pre className="mt-1 whitespace-pre-wrap font-mono text-xs">{result.error.detail}</pre>}
        </Alert>
      )}
      {result.public.length > 0 && <FileResults files={result.public} />}
      {result.hidden && (
        <p className="rounded-lg bg-surface-muted px-3 py-2 text-sm font-semibold">
          {t('exercises.hiddenTests', { passed: result.hidden.passed, total: result.hidden.total })}
        </p>
      )}
      {result.hints.length > 0 && (
        <ul className="list-inside list-disc space-y-1 text-sm text-muted-foreground">
          {result.hints.map((h) => <li key={h}>{h}</li>)}
        </ul>
      )}
    </section>
  )
}

interface FullFile {
  name: string
  visibility: string
  status: string
  passed: number
  failed: number
  errors: number
  detail?: string
  tests?: { name?: string; outcome?: string; message?: string }[]
}

/** Vue complète réservée au professeur : tous les fichiers, cachés compris, avec les messages. */
export function FullResultPanel({ result }: { result: Record<string, unknown> }) {
  const { t } = useTranslation()
  const files = (Array.isArray(result.files) ? result.files : []) as FullFile[]
  return (
    <div className="space-y-3">
      <p className="text-sm font-semibold">{String(result.status ?? '')} {result.detail ? `— ${String(result.detail)}` : ''}</p>
      {files.map((f) => (
        <div key={f.name} className="rounded-lg border border-border">
          <p className="flex items-center justify-between border-b border-border bg-surface-muted px-3 py-2 text-sm font-semibold">
            <span>{f.name} <span className="font-normal text-muted-foreground">({f.visibility === 'hidden' ? t('exercises.hidden') : t('exercises.public')})</span></span>
            <span className="tabular-nums">{f.passed} / {f.passed + f.failed + f.errors}</span>
          </p>
          <ul className="divide-y divide-border text-sm">
            {(f.tests ?? []).map((r, i) => (
              <li key={`${r.name}-${i}`} className="flex flex-col gap-1 px-3 py-2 sm:flex-row sm:justify-between">
                <code className="font-mono text-xs">{r.name}</code>
                <span className="text-right">
                  <Outcome outcome={r.outcome ?? 'error'} />
                  {r.message && <span className="block font-mono text-xs text-muted-foreground">{r.message}</span>}
                </span>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  )
}
