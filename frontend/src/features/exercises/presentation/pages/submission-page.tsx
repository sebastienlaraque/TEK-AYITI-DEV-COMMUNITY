import { ArrowLeft } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router-dom'

import { errorMessage } from '@/shared/lib/error-message'
import { Button } from '@/shared/ui/button'
import { Card } from '@/shared/ui/card'
import { CodeEditor } from '@/shared/ui/code-editor'
import { ErrorState, LoadingState } from '@/shared/ui/states'

import type { GradedResult } from '../../domain/exercise'
import { FullResultPanel, GradedResultPanel, ScoreBadge } from '../components'
import { useSubmission } from '../hooks'

function isGraded(r: unknown): r is GradedResult {
  return typeof r === 'object' && r !== null && 'public' in r
}

export function SubmissionPage() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const { id = '' } = useParams()
  const sub = useSubmission(id)
  if (sub.isPending) return <LoadingState />
  if (sub.isError) return <ErrorState message={errorMessage(sub.error, t)} />
  const s = sub.data
  return (
    <div className="space-y-4">
      <Button variant="ghost" size="sm" onClick={() => navigate(-1)}><ArrowLeft className="size-4" aria-hidden /> {t('common.cancel')}</Button>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-extrabold">{t('exercises.submissionTitle', { date: s.createdAt?.toLocaleString(i18n.language) ?? '' })}</h1>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          {s.verification === 'server_verified' ? t('exercises.verified') : t('exercises.clientReported')}
          <ScoreBadge score={s.score} />
        </div>
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-2">
          <h2 className="text-sm font-bold">{t('exercises.code')}</h2>
          <CodeEditor label={t('exercises.code')} value={s.code} readOnly height="360px" />
        </Card>
        <Card>
          {isGraded(s.result) ? <GradedResultPanel result={s.result} /> : (
            <FullResultPanel result={s.result} />
          )}
        </Card>
      </div>
    </div>
  )
}
