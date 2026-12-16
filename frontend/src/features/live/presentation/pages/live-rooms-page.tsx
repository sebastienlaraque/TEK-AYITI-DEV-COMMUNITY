import { Radio, Users } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'

import { hasRole } from '@/features/identity/domain/user'
import { useCurrentUser } from '@/features/identity/presentation/hooks'
import { errorMessage } from '@/shared/lib/error-message'
import { timeAgo } from '@/shared/lib/format'
import { Button } from '@/shared/ui/button'
import { Card } from '@/shared/ui/card'
import { Input } from '@/shared/ui/input'
import { PageHeader } from '@/shared/ui/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'

import { useLiveRooms, useStartLiveRoom } from '../hooks'

function StartRoom() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [title, setTitle] = useState('')
  const start = useStartLiveRoom()
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!title.trim()) return
    start.mutate(title, { onSuccess: (room) => navigate(`/live/${room.id}`) })
  }
  return (
    <Card>
      <form onSubmit={submit} className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <label className="flex-1 space-y-1">
          <span className="text-sm font-semibold">{t('liveCoding.newTitle')}</span>
          <Input value={title} maxLength={120} onChange={(e) => setTitle(e.target.value)} placeholder={t('liveCoding.titlePlaceholder')} />
        </label>
        <Button type="submit" loading={start.isPending} disabled={!title.trim()}>
          <Radio className="size-4" aria-hidden />{t('liveCoding.start')}
        </Button>
      </form>
    </Card>
  )
}

export function LiveRoomsPage() {
  const { t, i18n } = useTranslation()
  const { data: user } = useCurrentUser()
  const rooms = useLiveRooms()
  return (
    <div className="space-y-6">
      <PageHeader title={t('liveCoding.title')} intro={t('liveCoding.intro')} />
      {hasRole(user, 'mentor', 'admin') && <StartRoom />}
      {rooms.isPending ? (
        <LoadingState />
      ) : rooms.isError ? (
        <ErrorState message={errorMessage(rooms.error, t)} onRetry={() => void rooms.refetch()} />
      ) : rooms.data.length === 0 ? (
        <EmptyState title={t('liveCoding.empty')} />
      ) : (
        <ul className="grid gap-4 md:grid-cols-2">
          {rooms.data.map((r) => (
            <li key={r.id}>
              <Link to={`/live/${r.id}`} className="block h-full rounded-card">
                <Card className="flex h-full flex-col gap-2 transition-colors hover:border-accent">
                  <div className="flex items-center gap-2">
                    <span aria-hidden className="size-2.5 animate-pulse rounded-full bg-red-500" />
                    <h2 className="font-bold">{r.title}</h2>
                  </div>
                  <p className="text-sm text-muted-foreground">{t('liveCoding.hostedBy', { name: r.host.name, when: timeAgo(r.createdAt.toISOString(), i18n.language) })}</p>
                  <p className="mt-auto inline-flex items-center gap-1 text-xs text-muted-foreground"><Users className="size-3.5" aria-hidden />{t('liveCoding.viewers', { count: r.viewers })}</p>
                </Card>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
