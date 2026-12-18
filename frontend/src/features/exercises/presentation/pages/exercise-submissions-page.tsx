import { ArrowLeft } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'

import { errorMessage } from '@/shared/lib/error-message'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { Card } from '@/shared/ui/card'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'
import { tableHeadClass } from '@/shared/ui/table'
import { pageTitleClass } from '@/shared/ui/page-header'

import { ScoreBadge } from '../components'
import { useExerciseSubmissions, useReopen } from '../hooks'

export function ExerciseSubmissionsPage() {
  const { t, i18n } = useTranslation()
  const { id = '' } = useParams()
  const subs = useExerciseSubmissions(id)
  const reopen = useReopen(id)
  return (
    <div className="space-y-4">
      <Link to={`/gestion/exercices/${id}`} className="inline-flex items-center gap-1 text-sm font-semibold text-accent"><ArrowLeft className="size-4" aria-hidden /> {t('exercises.edit')}</Link>
      <h1 className={pageTitleClass}>{t('exercises.submissions')}</h1>
      {reopen.isSuccess && <Alert tone="success">{t('exercises.reopened')}</Alert>}
      {reopen.isError && <Alert tone="error">{errorMessage(reopen.error, t)}</Alert>}
      {subs.isPending ? <LoadingState /> : subs.isError ? <ErrorState message={errorMessage(subs.error, t)} /> : subs.data.length === 0 ? <EmptyState title={t('exercises.noHistory')} /> : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full min-w-[560px] text-left text-sm">
            <caption className="sr-only">{t('exercises.submissions')}</caption>
            <thead className={tableHeadClass}>
              <tr><th scope="col" className="px-4 py-3">{t('exercises.student')}</th><th scope="col" className="px-4 py-3">{t('exercises.date')}</th><th scope="col" className="px-4 py-3">{t('exercises.score')}</th><th scope="col" className="px-4 py-3"><span className="sr-only">Actions</span></th></tr>
            </thead>
            <tbody>
              {subs.data.map((s) => (
                <tr key={s.id} className="border-b border-border last:border-0">
                  <td className="px-4 py-3"><div className="font-semibold">{s.studentName || s.studentId.slice(0, 8)}</div>{s.studentEmail && <div className="text-xs text-muted-foreground">{s.studentEmail}</div>}</td>
                  <td className="px-4 py-3">{s.createdAt?.toLocaleString(i18n.language)}</td>
                  <td className="px-4 py-3"><ScoreBadge score={s.score} /></td>
                  <td className="space-x-2 whitespace-nowrap px-4 py-3 text-right">
                    <Button asChild variant="outline" size="sm"><Link to={`/soumissions/${s.id}`}>{t('exercises.view')}</Link></Button>
                    <Button variant="ghost" size="sm" loading={reopen.isPending && reopen.variables === s.studentId} onClick={() => reopen.mutate(s.studentId)}>{t('exercises.reopen')}</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  )
}
