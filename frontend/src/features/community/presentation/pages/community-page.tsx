import { CheckCircle2, Lock, MessageSquare, Pin, Plus } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router-dom'

import { errorMessage } from '@/shared/lib/error-message'
import { Button } from '@/shared/ui/button'
import { Card } from '@/shared/ui/card'
import { Input } from '@/shared/ui/input'
import { Badge, PageHeader } from '@/shared/ui/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'

import { AuthorLine } from '../components'
import { useTopics } from '../hooks'

const PAGE = 20

export function CommunityPage() {
  const { t } = useTranslation()
  const [params, setParams] = useSearchParams()
  const tag = params.get('tag') ?? ''
  const [search, setSearch] = useState('')
  const [offset, setOffset] = useState(0)
  const topics = useTopics(search, tag, offset)
  const setTag = (value: string) => {
    setOffset(0)
    setParams(value ? { tag: value } : {})
  }
  return (
    <div className="space-y-6">
      <PageHeader
        title={t('community.title')}
        intro={t('community.intro')}
        actions={<>
          <Button asChild variant="outline"><Link to="/communautes">{t('spaces.title')}</Link></Button>
          <Button asChild variant="accent"><Link to="/communaute/nouveau"><Plus className="size-4" aria-hidden />{t('community.ask')}</Link></Button>
        </>}
      />
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <Input type="search" aria-label={t('community.search')} placeholder={t('community.search')} value={search} onChange={(e) => { setSearch(e.target.value); setOffset(0) }} />
        {tag && <Button variant="outline" onClick={() => setTag('')}>#{tag} ✕</Button>}
      </div>
      {topics.isPending ? <LoadingState /> : topics.isError ? (
        <ErrorState message={errorMessage(topics.error, t)} onRetry={() => void topics.refetch()} />
      ) : topics.data.results.length === 0 ? <EmptyState title={t('community.empty')} /> : (
        <>
          <ul className="space-y-3">
            {topics.data.results.map((topic) => (
              <li key={topic.id}>
                <Card className="space-y-2 p-4 transition-colors hover:border-accent">
                  <div className="flex flex-wrap items-center gap-2">
                    {topic.pinned && <Badge tone="accent"><Pin className="size-3.5" aria-hidden />{t('community.pinned')}</Badge>}
                    {topic.solved && <Badge tone="success"><CheckCircle2 className="size-3.5" aria-hidden />{t('community.solved')}</Badge>}
                    {topic.locked && <Badge><Lock className="size-3.5" aria-hidden />{t('community.locked')}</Badge>}
                    {topic.hidden && <Badge tone="danger">{t('community.hidden')}</Badge>}
                  </div>
                  <Link to={`/communaute/${topic.id}`} className="block text-lg font-bold hover:text-accent">{topic.title}</Link>
                  {topic.excerpt && <p className="line-clamp-2 text-sm text-muted-foreground">{topic.excerpt}</p>}
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <AuthorLine author={topic.author} date={topic.lastActivityAt} />
                    <div className="flex flex-wrap items-center gap-2">
                      {topic.tags.map((tg) => (
                        <button key={tg} type="button" onClick={() => setTag(tg)} className="rounded-full bg-surface-muted px-2 py-0.5 text-xs hover:text-accent">#{tg}</button>
                      ))}
                      <span className="inline-flex items-center gap-1 text-xs text-muted-foreground"><MessageSquare className="size-3.5" aria-hidden />{topic.replyCount}</span>
                    </div>
                  </div>
                </Card>
              </li>
            ))}
          </ul>
          <div className="flex items-center justify-between">
            <Button variant="outline" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>{t('users.previous')}</Button>
            <span className="text-sm text-muted-foreground">{t('community.count', { count: topics.data.count })}</span>
            <Button variant="outline" disabled={offset + PAGE >= topics.data.count} onClick={() => setOffset(offset + PAGE)}>{t('users.next')}</Button>
          </div>
        </>
      )}
    </div>
  )
}
