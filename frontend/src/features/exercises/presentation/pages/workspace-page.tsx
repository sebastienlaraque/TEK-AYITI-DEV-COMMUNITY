import { ArrowLeft, Clock, Lightbulb, MessageSquare, Play, RotateCcw, Send } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'

import { useDependencies } from '@/app/dependencies-context'
import { ThreadPanel } from '@/features/community/presentation/thread-panel'
import { errorMessage } from '@/shared/lib/error-message'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { Card } from '@/shared/ui/card'
import { CodeEditor } from '@/shared/ui/code-editor'
import { RichText } from '@/shared/ui/rich-text'
import { ErrorState, LoadingState } from '@/shared/ui/states'

import { attemptsLeft, canSubmit, formatDuration, remainingSeconds, type GradedResult, type LocalRunResult, type Workspace } from '../../domain/exercise'
import { DifficultyBadge, GradedResultPanel, LocalResultPanel, ScoreBadge } from '../components'
import { useAutosave, useRun, useSubmit, useTimeTracking, useWorkspace } from '../hooks'

function Editor({ w, onLocked }: { w: Workspace; onLocked: () => void }) {
  const { t, i18n } = useTranslation()
  const [code, setCode] = useState(w.code)
  const [hintsShown, setHintsShown] = useState(0)
  const [local, setLocal] = useState<LocalRunResult | null>(null)
  const [graded, setGraded] = useState<GradedResult | null>(null)
  const saveState = useAutosave(w.exercise.id, code, !w.locked)
  const elapsed = useTimeTracking(w, onLocked)
  const run = useRun()
  const submit = useSubmit(w.exercise.id)
  const remaining = remainingSeconds({ ...w, timeSpentSeconds: elapsed })
  const left = attemptsLeft(w)
  const { exercises } = useDependencies()
  const hasVisibleTests = w.publicTests.length > 0
  useEffect(() => {
    if (hasVisibleTests && !w.locked) exercises.warmUpPython()
  }, [exercises, hasVisibleTests, w.locked])

  const doSubmit = (final: boolean) => {
    if (final && !window.confirm(t('exercises.finalConfirm'))) return
    submit.mutate({ code, final }, { onSuccess: (r) => { setGraded(r.result); setLocal(null) } })
  }

  return (
    <div className="grid gap-4 lg:gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
      <div className="space-y-3 lg:space-y-4">
        <Card className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <DifficultyBadge value={w.exercise.difficulty} />
            <span className="text-xs text-muted-foreground">{t('exercises.file', { name: w.exercise.studentFilename })}</span>
          </div>
          <h1 className="text-xl font-extrabold">{w.exercise.title}</h1>
          {!/^\s*#/.test(w.exercise.instructions) && <h2 className="text-sm font-bold">{t('exercises.instructions')}</h2>}
          <RichText className="text-sm leading-relaxed" text={w.exercise.instructions || w.exercise.shortDescription} />
          {w.exercise.hints.length > 0 && (
            <div className="space-y-2 border-t border-border pt-3">
              <h2 className="text-sm font-bold">{t('exercises.hints')}</h2>
              <ol className="list-inside list-decimal space-y-1 text-sm">
                {w.exercise.hints.slice(0, hintsShown).map((h) => <li key={h}>{h}</li>)}
              </ol>
              {hintsShown < w.exercise.hints.length && (
                <Button variant="outline" size="sm" onClick={() => setHintsShown(hintsShown + 1)}>
                  <Lightbulb className="size-4" aria-hidden /> {t('exercises.showHint')}
                </Button>
              )}
            </div>
          )}
        </Card>
        <Card className="space-y-2 text-sm">
          <div className="flex justify-between"><span>{t('exercises.best')}</span><ScoreBadge score={w.bestScore} /></div>
          <div className="flex justify-between"><span>{t('exercises.attempts', { used: w.attemptsUsed, allowed: w.attemptsAllowed })}</span></div>
          <div className="flex items-center justify-between">
            <span className="inline-flex items-center gap-1"><Clock className="size-4" aria-hidden />{t('exercises.timer')}</span>
            <span className="font-mono tabular-nums">{formatDuration(w.locked ? (w.finalSeconds ?? elapsed) : elapsed)}</span>
          </div>
          {remaining !== null && !w.locked && (
            <div className="flex justify-between font-semibold text-danger"><span>{t('exercises.remaining')}</span><span className="font-mono tabular-nums">{formatDuration(remaining)}</span></div>
          )}
        </Card>
        <Card className="space-y-2">
          <h2 className="text-sm font-bold">{t('exercises.history')}</h2>
          {w.submissions.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t('exercises.noHistory')}</p>
          ) : (
            <ul className="divide-y divide-border text-sm">
              {w.submissions.map((s) => (
                <li key={s.id} className="flex items-center justify-between py-2">
                  <Link className="text-accent underline-offset-4 hover:underline" to={`/soumissions/${s.id}`}>
                    {s.createdAt?.toLocaleString(i18n.language) ?? '—'}
                  </Link>
                  <ScoreBadge score={s.score} />
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card className="p-0">
          <details>
            <summary className="flex cursor-pointer items-center gap-2 p-4 text-sm font-bold">
              <MessageSquare className="size-4" aria-hidden /> {t('messages.askTeacher')}
            </summary>
            <div className="border-t border-border p-4">
              <ThreadPanel exerciseId={w.exercise.id} compact />
            </div>
          </details>
        </Card>
      </div>

      <div className="min-w-0 space-y-3 lg:space-y-4">
        {w.locked && <Alert tone="info">{t('exercises.locked')}</Alert>}
        {!w.locked && left === 0 && <Alert tone="error">{t('exercises.noAttempts')}</Alert>}
        {!w.locked && (w.exercise.status !== 'published' || !w.exercise.isActive) && <Alert tone="info">{t('exercises.closed')}</Alert>}
        <CodeEditor label={w.exercise.studentFilename} value={code} onChange={setCode} readOnly={w.locked} />
        <div className="flex flex-wrap items-center gap-1 lg:gap-2">
          <Button variant="outline" onClick={() => run.mutate({ w, code }, { onSuccess: (r) => { setLocal(r); setGraded(null) } })}
            loading={run.isPending} disabled={w.publicTests.length === 0}>
            {!run.isPending && <Play className="size-4" aria-hidden />} {run.isPending ? t('exercises.running') : t('exercises.run')}
          </Button>
          <Button variant="accent" onClick={() => doSubmit(false)} loading={submit.isPending} disabled={!canSubmit(w)}>
            {!submit.isPending && <Send className="size-4" aria-hidden />} {submit.isPending ? t('exercises.submitting') : t('exercises.submit')}
          </Button>
          <Button variant="primary" onClick={() => doSubmit(true)} disabled={!canSubmit(w) || submit.isPending}>
            {t('exercises.finalSubmit')}
          </Button>
          <Button variant="ghost" size="sm" disabled={w.locked} onClick={() => window.confirm(t('exercises.resetConfirm')) && setCode(w.starterCode)}>
            <RotateCcw className="size-4" aria-hidden /> {t('exercises.reset')}
          </Button>
          <span className="ml-auto text-xs text-muted-foreground" aria-live="polite">
            {saveState === 'saving' ? t('exercises.saving') : saveState === 'saved' ? t('exercises.saved') : ''}
          </span>
        </div>
        <p className="text-xs text-muted-foreground">
          {w.publicTests.length === 0 ? t('exercises.noVisibleTests') : t('exercises.runHelp')} {t('exercises.submitHelp')}
        </p>
        {run.isPending && <p className="text-sm text-muted-foreground">{t('exercises.loadingPython')}</p>}
        {submit.isError && <Alert tone="error">{errorMessage(submit.error, t)}</Alert>}
        {graded && <GradedResultPanel result={graded} />}
        {local && <LocalResultPanel result={local} />}
      </div>
    </div>
  )
}

export function WorkspacePage() {
  const { t } = useTranslation()
  const { id = '' } = useParams()
  const ws = useWorkspace(id)
  const refetch = ws.refetch
  const onLocked = useCallback(() => void refetch(), [refetch])
  return (
    <div className="space-y-4">
      <Link to="/exercices" className="inline-flex items-center gap-1 text-sm font-semibold text-accent">
        <ArrowLeft className="size-4" aria-hidden /> {t('exercises.backToList')}
      </Link>
      {ws.isPending ? <LoadingState /> : ws.isError ? <ErrorState message={errorMessage(ws.error, t)} onRetry={() => void ws.refetch()} /> : (
        <Editor key={ws.data.exercise.id} w={ws.data} onLocked={onLocked} />
      )}
    </div>
  )
}
