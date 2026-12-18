import { CheckCircle2, EyeOff, Lock, Pencil, Pin, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { cn } from '@/shared/lib/cn'
import { errorMessage } from '@/shared/lib/error-message'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { useConfirm } from '@/shared/ui/use-confirm'
import { Card } from '@/shared/ui/card'
import { Textarea } from '@/shared/ui/input'
import { Badge, pageTitleClass } from '@/shared/ui/page-header'
import { ErrorState, LoadingState } from '@/shared/ui/states'

import type { Reply, Topic } from '../../domain/community'
import { AuthorLine, PlainText, ReportButton } from '../components'
import { useTopic, useTopicActions } from '../hooks'

function ReplyCard({ topic, reply }: { topic: Topic; reply: Reply }) {
  const { t } = useTranslation()
  const confirm = useConfirm()
  const actions = useTopicActions(topic.id)
  const [editing, setEditing] = useState(false)
  const [body, setBody] = useState(reply.body)
  const isSolution = topic.solutionId === reply.id
  const onSave = (e: FormEvent) => {
    e.preventDefault()
    actions.editReply.mutate({ id: reply.id, body }, { onSuccess: () => setEditing(false) })
  }
  return (
    <li>
      <Card className={cn('space-y-3 p-4', isSolution && 'border-success', reply.hidden && 'opacity-60')}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <AuthorLine author={reply.author} date={reply.createdAt} />
          <div className="flex flex-wrap items-center gap-2">
            {isSolution && <Badge tone="success"><CheckCircle2 className="size-3.5" aria-hidden />{t('community.bestAnswer')}</Badge>}
            {reply.hidden && <Badge tone="danger">{t('community.hidden')}</Badge>}
          </div>
        </div>
        {editing ? (
          <form onSubmit={onSave} className="space-y-2">
            <Textarea aria-label={t('community.yourReply')} rows={4} value={body} onChange={(e) => setBody(e.target.value)} />
            <div className="flex gap-2">
              <Button type="submit" size="sm" loading={actions.editReply.isPending}>{t('common.save')}</Button>
              <Button type="button" size="sm" variant="ghost" onClick={() => setEditing(false)}>{t('common.cancel')}</Button>
            </div>
          </form>
        ) : (
          <PlainText text={reply.body} />
        )}
        <div className="flex flex-wrap gap-1">
          {topic.canMarkSolution && (
            <Button size="sm" variant="ghost" onClick={() => actions.solution.mutate(isSolution ? null : reply.id)}>
              <CheckCircle2 className="size-3.5" aria-hidden />{isSolution ? t('community.unmarkSolution') : t('community.markSolution')}
            </Button>
          )}
          {reply.canEdit && !editing && (
            <>
              <Button size="sm" variant="ghost" onClick={() => setEditing(true)}><Pencil className="size-3.5" aria-hidden />{t('exercises.edit')}</Button>
              <Button size="sm" variant="ghost" onClick={() => void confirm(t('community.deleteReplyConfirm')).then((ok) => ok && actions.deleteReply.mutate(reply.id))}>
                <Trash2 className="size-3.5" aria-hidden />{t('exercises.deleteTest')}
              </Button>
            </>
          )}
          {topic.canModerate && (
            <Button size="sm" variant="ghost" onClick={() => actions.hideReply.mutate({ id: reply.id, hidden: !reply.hidden })}>
              <EyeOff className="size-3.5" aria-hidden />{reply.hidden ? t('moderation.unhide') : t('moderation.hide')}
            </Button>
          )}
          <ReportButton targetType="reply" targetId={reply.id} />
        </div>
      </Card>
    </li>
  )
}

export function TopicPage() {
  const { t } = useTranslation()
  const confirm = useConfirm()
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const topic = useTopic(id)
  const actions = useTopicActions(id)
  const [body, setBody] = useState('')
  if (topic.isPending) return <LoadingState />
  if (topic.isError) return <ErrorState message={errorMessage(topic.error, t)} onRetry={() => void topic.refetch()} />
  const data = topic.data
  const onReply = (e: FormEvent) => {
    e.preventDefault()
    if (body.trim()) actions.reply.mutate(body, { onSuccess: () => setBody('') })
  }
  const error = actions.moderate.error ?? actions.solution.error ?? actions.remove.error ?? actions.deleteReply.error ?? actions.hideReply.error
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <Link to="/communaute" className="text-sm font-semibold text-accent">← {t('community.title')}</Link>
      {error && <Alert tone="error">{errorMessage(error, t)}</Alert>}
      <article className="space-y-4">
        <div className="flex flex-wrap gap-2">
          {data.pinned && <Badge tone="accent"><Pin className="size-3.5" aria-hidden />{t('community.pinned')}</Badge>}
          {data.locked && <Badge><Lock className="size-3.5" aria-hidden />{t('community.locked')}</Badge>}
          {data.hidden && <Badge tone="danger">{t('community.hiddenByModeration')}</Badge>}
        </div>
        <h1 className={pageTitleClass}>{data.title}</h1>
        <AuthorLine author={data.author} date={data.createdAt} />
        <Card><PlainText text={data.body} /></Card>
        <div className="flex flex-wrap items-center gap-2">
          {data.tags.map((tg) => <Link key={tg} to={`/communaute?tag=${encodeURIComponent(tg)}`} className="rounded-full bg-surface-muted px-2 py-0.5 text-xs hover:text-accent">#{tg}</Link>)}
        </div>
        <div className="flex flex-wrap gap-1">
          {data.canEdit && (
            <>
              <Button asChild size="sm" variant="outline"><Link to={`/communaute/${data.id}/modifier`}><Pencil className="size-3.5" aria-hidden />{t('exercises.edit')}</Link></Button>
              <Button size="sm" variant="ghost" onClick={() => void confirm(t('community.deleteConfirm')).then((ok) => ok && actions.remove.mutate(undefined, { onSuccess: () => navigate('/communaute') }))}>
                <Trash2 className="size-3.5" aria-hidden />{t('exercises.deleteTest')}
              </Button>
            </>
          )}
          {data.canModerate && (
            <>
              <Button size="sm" variant="ghost" onClick={() => actions.moderate.mutate({ pinned: !data.pinned })}><Pin className="size-3.5" aria-hidden />{data.pinned ? t('moderation.unpin') : t('moderation.pin')}</Button>
              <Button size="sm" variant="ghost" onClick={() => actions.moderate.mutate({ locked: !data.locked })}><Lock className="size-3.5" aria-hidden />{data.locked ? t('moderation.unlock') : t('moderation.lock')}</Button>
              <Button size="sm" variant="ghost" onClick={() => actions.moderate.mutate({ hidden: !data.hidden })}><EyeOff className="size-3.5" aria-hidden />{data.hidden ? t('moderation.unhide') : t('moderation.hide')}</Button>
            </>
          )}
          <ReportButton targetType="topic" targetId={data.id} />
        </div>
      </article>
      <section aria-labelledby="replies" className="space-y-3">
        <h2 id="replies" className="text-lg font-bold">{t('community.replies', { count: data.replies.length })}</h2>
        <ul className="space-y-3">
          {data.replies.map((r) => <ReplyCard key={r.id} topic={data} reply={r} />)}
        </ul>
        {data.locked && !data.canModerate ? (
          <Alert>{t('community.lockedHelp')}</Alert>
        ) : (
          <Card>
            <form onSubmit={onReply} className="space-y-3">
              <label htmlFor="reply-body" className="block text-sm font-semibold">{t('community.yourReply')}</label>
              <Textarea id="reply-body" rows={4} value={body} maxLength={10000} onChange={(e) => setBody(e.target.value)} />
              {actions.reply.isError && <Alert tone="error">{errorMessage(actions.reply.error, t)}</Alert>}
              <Button type="submit" loading={actions.reply.isPending} disabled={!body.trim()}>{t('community.sendReply')}</Button>
            </form>
          </Card>
        )}
      </section>
    </div>
  )
}
