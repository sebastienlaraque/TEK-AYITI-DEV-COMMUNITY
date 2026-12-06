import { Archive, Lock, Plus, Trash2, UserMinus, UserPlus, Users } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { hasRole } from '@/features/identity/domain/user'
import { useCurrentUser } from '@/features/identity/presentation/hooks'
import { errorMessage } from '@/shared/lib/error-message'
import { ApiError } from '@/shared/lib/http'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { Card, CardTitle } from '@/shared/ui/card'
import { FormField } from '@/shared/ui/form-field'
import { Input, Textarea } from '@/shared/ui/input'
import { Badge, PageHeader, selectClass } from '@/shared/ui/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'

import type { Community, CommunityInput } from '../../domain/community'
import { AuthorLine } from '../components'
import { useCommunities, useCommunity, useCommunityActions, useCommunityMembers, useTopics } from '../hooks'

function CommunityForm({ initial, onDone }: { initial?: Community; onDone?: (c: Community) => void }) {
  const { t } = useTranslation()
  const { save } = useCommunityActions()
  const [form, setForm] = useState<CommunityInput>({
    name: initial?.name ?? '', description: initial?.description ?? '', visibility: initial?.visibility ?? 'open',
  })
  const errors = save.error instanceof ApiError ? save.error.fieldErrors() : {}
  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate({ id: initial?.id, input: { ...form, archived: initial?.archived } }, {
      onSuccess: (c) => { if (!initial) setForm({ name: '', description: '', visibility: 'open' }); onDone?.(c) },
    })
  }
  return (
    <form noValidate onSubmit={onSubmit} className="space-y-3">
      {save.isError && <Alert tone="error">{errorMessage(save.error, t)}</Alert>}
      {save.isSuccess && initial && <Alert tone="success">{t('common.saved')}</Alert>}
      <FormField label={t('spaces.name')} error={errors.name}>
        <Input value={form.name} maxLength={80} onChange={(e) => setForm({ ...form, name: e.target.value })} />
      </FormField>
      <FormField label={t('spaces.description')} error={errors.description}>
        <Textarea rows={3} maxLength={500} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
      </FormField>
      <FormField label={t('spaces.visibility')} hint={t(`spaces.visibilityHelp.${form.visibility}`)}>
        <select className={`${selectClass} w-full`} value={form.visibility} onChange={(e) => setForm({ ...form, visibility: e.target.value as CommunityInput['visibility'] })}>
          <option value="open">{t('spaces.open')}</option>
          <option value="closed">{t('spaces.closed')}</option>
        </select>
      </FormField>
      <Button type="submit" loading={save.isPending}>{initial ? t('common.save') : <><Plus className="size-4" aria-hidden />{t('spaces.create')}</>}</Button>
    </form>
  )
}

function JoinButton({ c }: { c: Community }) {
  const { t } = useTranslation()
  const { join, leave } = useCommunityActions()
  if (c.isMember) {
    return <Button size="sm" variant="outline" loading={leave.isPending} onClick={() => leave.mutate(c.id)}>{t('spaces.leave')}</Button>
  }
  if (c.visibility === 'closed' || c.archived) return null
  return <Button size="sm" variant="accent" loading={join.isPending} onClick={() => join.mutate(c.id)}>{t('spaces.join')}</Button>
}

function SpaceBadges({ c }: { c: Community }) {
  const { t } = useTranslation()
  return (
    <>
      {c.visibility === 'closed' && <Badge><Lock className="size-3.5" aria-hidden />{t('spaces.closed')}</Badge>}
      {c.archived && <Badge tone="warning"><Archive className="size-3.5" aria-hidden />{t('spaces.archived')}</Badge>}
      {c.isMember && <Badge tone="success">{t('spaces.member')}</Badge>}
    </>
  )
}

export function CommunitiesPage() {
  const { t } = useTranslation()
  const list = useCommunities()
  return (
    <div className="space-y-6">
      <PageHeader title={t('spaces.title')} intro={t('spaces.intro')}
        actions={<Button asChild variant="outline"><Link to="/communaute">{t('community.title')}</Link></Button>} />
      <AdminCreate />
      {list.isPending ? <LoadingState /> : list.isError ? <ErrorState message={errorMessage(list.error, t)} onRetry={() => void list.refetch()} /> :
        list.data.length === 0 ? <EmptyState title={t('spaces.empty')} /> : (
          <ul className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {list.data.map((c) => (
              <li key={c.id}>
                <Card className="flex h-full flex-col gap-3 p-4">
                  <div className="flex flex-wrap gap-2"><SpaceBadges c={c} /></div>
                  <Link to={`/communautes/${c.id}`} className="text-lg font-bold hover:text-accent">{c.name}</Link>
                  {c.description && <p className="text-sm text-muted-foreground">{c.description}</p>}
                  <div className="mt-auto flex items-center justify-between">
                    <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                      <Users className="size-3.5" aria-hidden />{t('spaces.counts', { members: c.memberCount, topics: c.topicCount })}
                    </span>
                    <JoinButton c={c} />
                  </div>
                </Card>
              </li>
            ))}
          </ul>
        )}
    </div>
  )
}

/** Le formulaire de création n'est proposé qu'aux administrateurs (le serveur le vérifie de toute façon). */
function AdminCreate() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { data: user } = useCurrentUser()
  if (!hasRole(user, 'admin')) return null
  return (
    <Card className="space-y-3">
      <CardTitle>{t('spaces.new')}</CardTitle>
      <CommunityForm onDone={(c) => navigate(`/communautes/${c.id}`)} />
    </Card>
  )
}

function Members({ c }: { c: Community }) {
  const { t } = useTranslation()
  const members = useCommunityMembers(c.id, c.isMember || c.canManage)
  const { addMember, removeMember } = useCommunityActions()
  const [email, setEmail] = useState('')
  if (!(c.isMember || c.canManage)) return null
  const onAdd = (e: FormEvent) => {
    e.preventDefault()
    if (email.trim()) addMember.mutate({ id: c.id, email }, { onSuccess: () => setEmail('') })
  }
  return (
    <Card className="space-y-3">
      <CardTitle>{t('spaces.members', { count: members.data?.length ?? c.memberCount })}</CardTitle>
      {c.canManage && (
        <form onSubmit={onAdd} className="flex gap-2">
          <Input type="email" aria-label={t('spaces.addByEmail')} placeholder={t('spaces.addByEmail')} value={email} onChange={(e) => setEmail(e.target.value)} />
          <Button type="submit" loading={addMember.isPending}><UserPlus className="size-4" aria-hidden />{t('spaces.add')}</Button>
        </form>
      )}
      {(addMember.isError || removeMember.isError) && <Alert tone="error">{errorMessage(addMember.error ?? removeMember.error, t)}</Alert>}
      <ul className="divide-y divide-border">
        {(members.data ?? []).map((m) => (
          <li key={m.id ?? m.fullName} className="flex items-center justify-between py-2">
            <AuthorLine author={m} />
            {c.canManage && m.id && (
              <Button variant="ghost" size="icon" aria-label={t('spaces.remove', { name: m.fullName })} onClick={() => removeMember.mutate({ id: c.id, userId: m.id! })}>
                <UserMinus className="size-4" aria-hidden />
              </Button>
            )}
          </li>
        ))}
      </ul>
    </Card>
  )
}

function ManagePanel({ c }: { c: Community }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { save, remove } = useCommunityActions()
  if (!c.canManage) return null
  return (
    <Card className="space-y-4">
      <CardTitle>{t('spaces.manage')}</CardTitle>
      <CommunityForm initial={c} />
      <div className="flex flex-wrap gap-2 border-t border-border pt-4">
        <Button variant="outline" size="sm" loading={save.isPending}
          onClick={() => save.mutate({ id: c.id, input: { name: c.name, description: c.description, visibility: c.visibility, archived: !c.archived } })}>
          <Archive className="size-4" aria-hidden />{c.archived ? t('spaces.unarchive') : t('spaces.archive')}
        </Button>
        <Button variant="ghost" size="sm" loading={remove.isPending}
          onClick={() => window.confirm(t('spaces.deleteConfirm')) && remove.mutate(c.id, { onSuccess: () => navigate('/communautes') })}>
          <Trash2 className="size-4" aria-hidden />{t('exercises.deleteTest')}
        </Button>
      </div>
      {(save.isError || remove.isError) && <Alert tone="error">{errorMessage(save.error ?? remove.error, t)}</Alert>}
    </Card>
  )
}

export function CommunitySpacePage() {
  const { t } = useTranslation()
  const { id = '' } = useParams()
  const space = useCommunity(id)
  const topics = useTopics('', '', 0, id)
  if (space.isPending) return <LoadingState />
  if (space.isError) return <ErrorState message={errorMessage(space.error, t)} onRetry={() => void space.refetch()} />
  const c = space.data
  const canPost = !c.archived && (c.isMember || c.canManage)
  return (
    <div className="space-y-6">
      <Link to="/communautes" className="text-sm font-semibold text-accent">← {t('spaces.title')}</Link>
      <header className="space-y-2">
        <div className="flex flex-wrap gap-2"><SpaceBadges c={c} /></div>
        <PageHeader title={c.name} intro={c.description || undefined}
          actions={<>
            <JoinButton c={c} />
            {canPost && <Button asChild variant="accent" size="sm"><Link to={`/communaute/nouveau?c=${c.id}`}><Plus className="size-4" aria-hidden />{t('spaces.post')}</Link></Button>}
          </>} />
      </header>
      {!c.isMember && !c.canManage && c.visibility === 'open' && !c.archived && <Alert>{t('spaces.joinToPost')}</Alert>}
      <div className="grid gap-6 lg:grid-cols-[1fr_22rem]">
        <section aria-labelledby="space-topics" className="space-y-3">
          <h2 id="space-topics" className="text-lg font-bold">{t('spaces.topics')}</h2>
          {topics.isPending ? <LoadingState /> : topics.isError ? <ErrorState message={errorMessage(topics.error, t)} /> :
            topics.data.results.length === 0 ? <EmptyState title={t('spaces.noTopics')} /> : (
              <ul className="space-y-3">
                {topics.data.results.map((tp) => (
                  <li key={tp.id}>
                    <Card className="space-y-2 p-4">
                      <Link to={`/communaute/${tp.id}`} className="font-bold hover:text-accent">{tp.title}</Link>
                      <AuthorLine author={tp.author} date={tp.lastActivityAt} />
                    </Card>
                  </li>
                ))}
              </ul>
            )}
        </section>
        <aside className="space-y-4">
          <ManagePanel c={c} />
          <Members c={c} />
        </aside>
      </div>
    </div>
  )
}
