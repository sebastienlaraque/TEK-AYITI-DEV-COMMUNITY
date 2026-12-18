import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'

import { errorMessage } from '@/shared/lib/error-message'
import { formatDate } from '@/shared/lib/format'
import { Avatar } from '@/shared/ui/avatar'
import { Card, CardTitle } from '@/shared/ui/card'
import { Badge, Stat, pageTitleClass } from '@/shared/ui/page-header'
import { ErrorState, LoadingState } from '@/shared/ui/states'

import { usePublicProfile } from '../hooks'

export function PublicProfilePage() {
  const { t, i18n } = useTranslation()
  const { id = '' } = useParams()
  const profile = usePublicProfile(id)
  if (profile.isPending) return <LoadingState />
  if (profile.isError) return <ErrorState message={errorMessage(profile.error, t)} onRetry={() => void profile.refetch()} />
  const p = profile.data
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <header className="flex flex-col items-center gap-3 text-center sm:flex-row sm:text-left">
        <Avatar userId={p.id} name={p.fullName} version={p.avatarVersion} size="xl" />
        <div className="space-y-1">
          <h1 className={pageTitleClass}>{p.fullName}</h1>
          <p className="text-sm text-muted-foreground">
            {t(`roles.${p.role}`)}{p.groupName && ` · ${p.groupName}`}{p.createdAt && ` · ${t('profile.memberSince', { date: formatDate(p.createdAt, i18n.language) })}`}
          </p>
        </div>
      </header>
      {p.bio && <Card><p className="whitespace-pre-wrap break-words">{p.bio}</p></Card>}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {p.role === 'student' ? (
          <>
            <Stat label={t('learning.done')} value={p.stats.exercisesDone} />
            <Stat label={t('learning.points')} value={p.stats.points} />
          </>
        ) : <Stat label={t('profile.authored')} value={p.stats.authoredExercises} />}
        <Stat label={t('community.title')} value={p.stats.topics} />
        <Stat label={t('projects.title')} value={p.stats.projects} />
      </div>
      {p.projects.length > 0 && (
        <Card className="space-y-3">
          <CardTitle>{t('projects.title')}</CardTitle>
          <ul className="divide-y divide-border">
            {p.projects.map((pr) => (
              <li key={pr.id} className="space-y-1 py-3">
                <Link to={`/projets/${pr.id}`} className="font-semibold hover:text-accent">{pr.title}</Link>
                <p className="text-sm text-muted-foreground">{pr.summary}</p>
                <div className="flex flex-wrap gap-1">{pr.tech.map((x) => <Badge key={x} tone="accent">{x}</Badge>)}</div>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  )
}
