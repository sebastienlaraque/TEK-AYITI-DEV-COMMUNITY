import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'

import { ApiError } from '@/shared/lib/http'
import { errorMessage } from '@/shared/lib/error-message'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { Card } from '@/shared/ui/card'
import { FormField } from '@/shared/ui/form-field'
import { Input, Textarea } from '@/shared/ui/input'
import { PageHeader, selectClass } from '@/shared/ui/page-header'
import { LoadingState } from '@/shared/ui/states'

import { parseTags } from '../../domain/community'
import { useCommunities, useSaveTopic, useTopic } from '../hooks'

export function TopicEditorPage() {
  const { id } = useParams()
  const [params] = useSearchParams()
  const existing = useTopic(id ?? '')
  if (id && existing.isPending) return <LoadingState />
  const d = id ? existing.data : undefined
  return <TopicForm key={id ?? 'new'} id={id} initial={{ title: d?.title ?? '', body: d?.body ?? '', tags: d?.tags.join(', ') ?? '',
    communityId: d?.communityId ?? params.get('c') ?? '' }} />
}

function TopicForm({ id, initial }: { id?: string | undefined; initial: { title: string; body: string; tags: string; communityId: string } }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const save = useSaveTopic()
  const [title, setTitle] = useState(initial.title)
  const [body, setBody] = useState(initial.body)
  const [tags, setTags] = useState(initial.tags)
  const [space, setSpace] = useState(initial.communityId)
  const spaces = useCommunities()
  const postable = (spaces.data ?? []).filter((c) => !c.archived && (c.isMember || c.canManage))
  const fieldErrors = save.error instanceof ApiError ? save.error.fieldErrors() : {}
  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate({ id, input: { title, body, tags: parseTags(tags), communityId: space || null } }, { onSuccess: (topic) => navigate(`/communaute/${topic.id}`) })
  }
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader title={id ? t('community.editTitle') : t('community.ask')} intro={t('community.askIntro')} />
      <Card>
        <form noValidate onSubmit={onSubmit} className="space-y-4">
          {save.isError && <Alert tone="error">{errorMessage(save.error, t)}</Alert>}
          <FormField label={t('community.topicTitle')} hint={t('community.titleHint')} error={fieldErrors.title}>
            <Input value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} required />
          </FormField>
          <FormField label={t('community.body')} hint={t('community.bodyHint')} error={fieldErrors.body}>
            <Textarea rows={10} value={body} maxLength={10000} onChange={(e) => setBody(e.target.value)} required />
          </FormField>
          {!id && (
            <FormField label={t('spaces.where')} hint={t('spaces.whereHint')} error={fieldErrors.community_id}>
              <select className={`${selectClass} w-full`} value={space} onChange={(e) => setSpace(e.target.value)}>
                <option value="">{t('spaces.general')}</option>
                {postable.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </FormField>
          )}
          <FormField label={t('community.tags')} hint={t('community.tagsHint')} error={fieldErrors.tags}>
            <Input value={tags} onChange={(e) => setTags(e.target.value)} />
          </FormField>
          <div className="flex gap-2">
            <Button type="submit" loading={save.isPending}>{id ? t('common.save') : t('community.publish')}</Button>
            <Button type="button" variant="ghost" onClick={() => navigate(-1)}>{t('common.cancel')}</Button>
          </div>
        </form>
      </Card>
    </div>
  )
}
