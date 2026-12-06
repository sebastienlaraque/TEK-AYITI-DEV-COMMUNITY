import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'

import { errorMessage } from '@/shared/lib/error-message'
import { formatDuration, timeAgo } from '@/shared/lib/format'
import { Avatar } from '@/shared/ui/avatar'
import { Card } from '@/shared/ui/card'
import { Input } from '@/shared/ui/input'
import { PageHeader, ProgressBar } from '@/shared/ui/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'

import { isOnline } from '../../domain/learning'
import { OnlineDot } from '../components'
import { useStudent, useStudents, useTeachers } from '../hooks'
import { ProgressTable, SummaryStats } from './progress-page'

export function StudentsPage() {
  const { t, i18n } = useTranslation()
  const students = useStudents()
  const [search, setSearch] = useState('')
  const rows = useMemo(() => {
    const q = search.trim().toLowerCase()
    return (students.data ?? []).filter((s) => !q || `${s.fullName} ${s.email} ${s.groupName}`.toLowerCase().includes(q))
  }, [students.data, search])
  return (
    <div className="space-y-6">
      <PageHeader title={t('tracking.studentsTitle')} intro={t('tracking.studentsIntro')} />
      <Input type="search" aria-label={t('users.search')} placeholder={t('users.search')} value={search} onChange={(e) => setSearch(e.target.value)} />
      {students.isPending ? <LoadingState /> : students.isError ? (
        <ErrorState message={errorMessage(students.error, t)} onRetry={() => void students.refetch()} />
      ) : rows.length === 0 ? <EmptyState title={t('tracking.noStudents')} /> : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full min-w-[760px] text-sm">
            <thead className="bg-surface-muted text-left text-xs uppercase tracking-wide text-muted-foreground">
              <tr>
                <th scope="col" className="px-4 py-3">{t('users.name')}</th>
                <th scope="col" className="px-4 py-3">{t('learning.percent')}</th>
                <th scope="col" className="px-4 py-3 text-right">{t('learning.done')}</th>
                <th scope="col" className="px-4 py-3 text-right">{t('learning.points')}</th>
                <th scope="col" className="px-4 py-3 text-right">{t('learning.average')}</th>
                <th scope="col" className="px-4 py-3 text-right">{t('learning.time')}</th>
                <th scope="col" className="px-4 py-3">{t('tracking.lastActivity')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows.map((s) => (
                <tr key={s.id}>
                  <td className="px-4 py-3">
                    <Link to={`/suivi/etudiants/${s.id}`} className="flex items-center gap-2 font-semibold hover:text-accent">
                      <OnlineDot online={isOnline(s.lastActivityAt)} />
                      {s.fullName}
                    </Link>
                    <span className="text-xs text-muted-foreground">{s.groupName || s.email}</span>
                  </td>
                  <td className="px-4 py-3"><div className="flex w-32 items-center gap-2"><ProgressBar value={s.percent} label={s.fullName} /><span className="text-xs tabular-nums">{s.percent} %</span></div></td>
                  <td className="px-4 py-3 text-right tabular-nums">{s.done} / {s.total}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{s.points}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{s.averageBest === null ? '—' : `${s.averageBest} %`}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{formatDuration(s.timeSpentSeconds)}</td>
                  <td className="px-4 py-3 text-muted-foreground">{timeAgo(s.lastActivityAt, i18n.language) ?? t('tracking.never')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  )
}

export function StudentDetailPage() {
  const { t, i18n } = useTranslation()
  const { id = '' } = useParams()
  const detail = useStudent(id)
  if (detail.isPending) return <LoadingState />
  if (detail.isError) return <ErrorState message={errorMessage(detail.error, t)} onRetry={() => void detail.refetch()} />
  const { student, summary, exercises } = detail.data
  return (
    <div className="space-y-6">
      <Link to="/suivi" className="text-sm font-semibold text-accent">← {t('tracking.studentsTitle')}</Link>
      <header className="flex items-center gap-4">
        <Avatar userId={student.id} name={student.fullName} size="lg" />
        <div>
          <h1 className="text-2xl font-extrabold">{student.fullName}</h1>
          <p className="text-sm text-muted-foreground">
            {student.email}{student.groupName && ` · ${student.groupName}`} · {t('tracking.lastActivity')} : {timeAgo(student.lastActivityAt, i18n.language) ?? t('tracking.never')}
          </p>
        </div>
      </header>
      <SummaryStats summary={summary} />
      <ProgressTable items={exercises} linkTo={(e) => `/gestion/exercices/${e.exerciseId}/direct`} />
    </div>
  )
}

export function TeachersPage() {
  const { t, i18n } = useTranslation()
  const teachers = useTeachers()
  if (teachers.isPending) return <LoadingState />
  if (teachers.isError) return <ErrorState message={errorMessage(teachers.error, t)} onRetry={() => void teachers.refetch()} />
  return (
    <div className="space-y-6">
      <PageHeader title={t('tracking.teachersTitle')} intro={t('tracking.teachersIntro')} />
      {teachers.data.length === 0 ? <EmptyState title={t('tracking.noTeachers')} /> : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full min-w-[760px] text-sm">
            <thead className="bg-surface-muted text-left text-xs uppercase tracking-wide text-muted-foreground">
              <tr>
                <th scope="col" className="px-4 py-3">{t('users.name')}</th>
                <th scope="col" className="px-4 py-3 text-right">{t('tracking.published')}</th>
                <th scope="col" className="px-4 py-3 text-right">{t('tracking.drafts')}</th>
                <th scope="col" className="px-4 py-3 text-right">{t('tracking.submissionsReceived')}</th>
                <th scope="col" className="px-4 py-3 text-right">{t('tracking.studentsReached')}</th>
                <th scope="col" className="px-4 py-3 text-right">{t('learning.average')}</th>
                <th scope="col" className="px-4 py-3">{t('tracking.lastActivity')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {teachers.data.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-3">
                    <span className="flex items-center gap-2 font-semibold"><OnlineDot online={isOnline(r.lastActivityAt)} />{r.fullName}</span>
                    <span className="text-xs text-muted-foreground">{r.email} · {t(`roles.${r.role}`)}</span>
                  </td>
                  <td className="px-4 py-3 text-right tabular-nums">{r.published}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{r.drafts}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{r.submissionsReceived}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{r.studentsReached}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{r.averageScore === null ? '—' : `${r.averageScore} %`}</td>
                  <td className="px-4 py-3 text-muted-foreground">{timeAgo(r.lastActivityAt, i18n.language) ?? t('tracking.never')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  )
}
