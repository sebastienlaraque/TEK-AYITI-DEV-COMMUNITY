import { useTranslation } from 'react-i18next'
import { Link, useParams, useSearchParams } from 'react-router-dom'

import { hasRole } from '@/features/identity/domain/user'
import { useCurrentUser } from '@/features/identity/presentation/hooks'
import { cn } from '@/shared/lib/cn'
import { errorMessage } from '@/shared/lib/error-message'
import { timeAgo } from '@/shared/lib/format'
import { Avatar } from '@/shared/ui/avatar'
import { Card } from '@/shared/ui/card'
import { PageHeader } from '@/shared/ui/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'

import { useInbox, useThread } from '../hooks'
import { ThreadPanel } from '../thread-panel'

export function InboxPage() {
  const { t, i18n } = useTranslation()
  const inbox = useInbox()
  const { data: user } = useCurrentUser()
  const staff = hasRole(user, 'mentor', 'admin')
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader title={t('messages.title')} intro={staff ? t('messages.staffIntro') : t('messages.intro')} />
      {inbox.isPending ? <LoadingState /> : inbox.isError ? (
        <ErrorState message={errorMessage(inbox.error, t)} onRetry={() => void inbox.refetch()} />
      ) : inbox.data.length === 0 ? <EmptyState title={t('messages.empty')}>{!staff && t('messages.emptyHelp')}</EmptyState> : (
        <ul className="space-y-2">
          {inbox.data.map((c) => (
            <li key={`${c.exerciseId}-${c.student.id}`}>
              <Link to={`/messages/${c.exerciseId}${staff ? `?etudiant=${c.student.id}` : ''}`} className="block rounded-card">
                <Card className={cn('flex items-center gap-3 p-4 transition-colors hover:border-accent', c.unread > 0 && 'border-accent')}>
                  <Avatar userId={staff ? c.student.id : c.lastAuthor.id} name={staff ? c.student.fullName : c.lastAuthor.fullName} version={staff ? c.student.avatarVersion : c.lastAuthor.avatarVersion} />
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-semibold">{staff ? `${c.student.fullName} · ${c.exercise}` : c.exercise}</p>
                    <p className="truncate text-sm text-muted-foreground">{c.lastMine ? `${t('learning.you')} : ` : ''}{c.lastMessage}</p>
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    <span className="text-xs text-muted-foreground">{timeAgo(c.lastAt, i18n.language)}</span>
                    {c.unread > 0 && <span className="rounded-full bg-accent px-2 text-xs font-bold text-accent-foreground">{c.unread}</span>}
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

export function ThreadPage() {
  const { t } = useTranslation()
  const { exerciseId = '' } = useParams()
  const [params] = useSearchParams()
  const studentId = params.get('etudiant') ?? undefined
  const thread = useThread(exerciseId, studentId)
  const { data: user } = useCurrentUser()
  const staff = hasRole(user, 'mentor', 'admin')
  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <Link to="/messages" className="text-sm font-semibold text-accent">← {t('messages.title')}</Link>
      {thread.data && (
        <PageHeader
          title={thread.data.exercise.title}
          intro={staff ? t('messages.withStudent', { name: thread.data.student.fullName }) : t('messages.withTeacher', { name: thread.data.teacher.fullName })}
        />
      )}
      <ThreadPanel exerciseId={exerciseId} studentId={studentId} />
      {!staff && <Link to={`/exercices/${exerciseId}`} className="text-sm font-semibold text-accent">{t('messages.backToExercise')}</Link>}
    </div>
  )
}
