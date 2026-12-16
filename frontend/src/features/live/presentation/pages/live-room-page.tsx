import { ArrowLeft, Eye, Hand, Pencil, Play, Square, Users } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { useCurrentUser } from '@/features/identity/presentation/hooks'
import { cn } from '@/shared/lib/cn'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { Card } from '@/shared/ui/card'
import { CodeEditor } from '@/shared/ui/code-editor'
import { Badge } from '@/shared/ui/page-header'
import { EmptyState, LoadingState } from '@/shared/ui/states'

import { canAssign, isHost, studentsWatching, writerName, type LiveRoomState } from '../../domain/live'
import { useCloseLiveRoom, useLiveRoom } from '../hooks'

function StatusPill({ status }: { status: string }) {
  const { t } = useTranslation()
  const tone = status === 'open' ? 'success' : status === 'refused' || status === 'closed' ? 'danger' : 'warning'
  return <Badge tone={tone}>{t(`liveCoding.status.${status}`)}</Badge>
}

function Participants({ room, me, onPass }: { room: LiveRoomState; me: { id: string; role: string } | undefined; onPass: (id: string) => void }) {
  const { t } = useTranslation()
  const assign = canAssign(room, me)
  return (
    <Card className="space-y-2">
      <h2 className="inline-flex items-center gap-2 font-bold"><Users className="size-4" aria-hidden />{t('liveCoding.participants', { count: room.viewers.length })}</h2>
      <ul className="space-y-1">
        {room.viewers.map((p) => (
          <li key={p.id} className="flex items-center justify-between gap-2 text-sm">
            <span className={cn('truncate', p.id === room.writerId && 'font-bold')}>
              {p.name}
              {p.id === room.host.id && <span className="text-muted-foreground"> · {t('liveCoding.host')}</span>}
              {p.id === room.writerId && <Pencil className="ml-1 inline size-3.5" aria-label={t('liveCoding.writing')} />}
            </span>
            {assign && p.id !== room.writerId && (
              <Button size="sm" variant="ghost" onClick={() => onPass(p.id)}>
                <Hand className="size-3.5" aria-hidden />{p.id === me?.id ? t('liveCoding.takeBack') : t('liveCoding.giveHand')}
              </Button>
            )}
          </li>
        ))}
      </ul>
    </Card>
  )
}

export function LiveRoomPage() {
  const { t } = useTranslation()
  const { roomId = '' } = useParams()
  const navigate = useNavigate()
  const { data: user } = useCurrentUser()
  const me = user?.id
  const live = useLiveRoom(roomId, me)
  const close = useCloseLiveRoom()
  const { room } = live

  if (live.status === 'refused' && !room) return <EmptyState title={t('liveCoding.notFound')}><Link to="/live">{t('liveCoding.backToList')}</Link></EmptyState>
  if (!room) return <LoadingState />

  const host = isHost(room, me)
  const runningName = room.runningBy ? (room.viewers.find((v) => v.id === room.runningBy)?.name ?? '') : ''
  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-center gap-3">
        <Button asChild variant="ghost" size="icon" aria-label={t('liveCoding.backToList')}><Link to="/live"><ArrowLeft className="size-5" aria-hidden /></Link></Button>
        <div className="min-w-0 flex-1 basis-[calc(100%-4rem)] sm:basis-0">
          <span className="whitespace-nowrap text-xs font-semibold uppercase tracking-[0.08em] text-accent">{t('liveCoding.kicker')}</span>
          <h1 className="truncate text-xl font-extrabold">{room.title}</h1>
        </div>
        <StatusPill status={room.closed ? 'closed' : live.status} />
        <Badge tone="neutral"><Eye className="size-3.5" aria-hidden />{t('liveCoding.studentsWatching', { count: studentsWatching(room) })}</Badge>
        <Badge tone="accent"><Pencil className="size-3.5" aria-hidden />{t('liveCoding.writerIs', { name: writerName(room) })}</Badge>
        {live.canWrite && !host && !canAssign(room, user ?? undefined) && <Button variant="outline" size="sm" onClick={live.release}>{t('liveCoding.release')}</Button>}
        {live.canWrite && (
          <Button size="sm" onClick={() => void live.run()} loading={live.running} title="Ctrl/⌘ + Enter">
            <Play className="size-4" aria-hidden />{t('liveCoding.run')}
          </Button>
        )}
        {host && !room.closed && (
          <Button variant="danger" size="sm" loading={close.isPending} onClick={() => close.mutate(room.id, { onSuccess: () => navigate('/live') })}>
            <Square className="size-4" aria-hidden />{t('liveCoding.end')}
          </Button>
        )}
      </header>

      {room.closed && <Alert tone="info">{t('liveCoding.ended')}</Alert>}
      {live.error && (
        <Alert tone="error">
          {live.error} <button type="button" className="ml-2 underline" onClick={live.clearError}>{t('liveCoding.dismiss')}</button>
        </Alert>
      )}

      <div className="grid gap-4 lg:grid-cols-[1fr_18rem]">
        <div
          className="min-w-0 space-y-3"
          onKeyDown={(e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === 'Enter' && live.canWrite) {
              e.preventDefault()
              void live.run()
            }
          }}
        >
          <CodeEditor
            label={t('liveCoding.editor')}
            value={live.editorValue}
            onChange={live.edit}
            readOnly={!live.canWrite}
            monacoOnMobile
            height="max(320px, calc(100dvh - 360px))"
          />
          <Card className="space-y-2">
            <h2 className="font-bold">{t('liveCoding.output')}</h2>
            <pre className="max-h-72 overflow-auto rounded-lg bg-slate-950 p-3 font-mono text-sm text-slate-100" aria-live="polite">
              {room.runningBy
                ? t('liveCoding.running', { name: runningName })
                : room.lastRun
                  ? <span className={room.lastRun.ok ? undefined : 'text-red-300'}>{room.lastRun.output || t('liveCoding.noOutput')}</span>
                  : <span className="text-slate-400">{t('liveCoding.outputHint')}</span>}
            </pre>
          </Card>
        </div>
        <Participants room={room} me={user ? { id: user.id, role: user.role } : undefined} onPass={live.passTo} />
      </div>
    </div>
  )
}
