import { Archive, Check, Clock, ImageUp, Lock, Plus, Trash2, UserMinus, UserPlus, Users, X } from 'lucide-react'
import { useState, type ChangeEvent, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { hasRole } from '@/features/identity/domain/user'
import { useCurrentUser } from '@/features/identity/presentation/hooks'
import { errorMessage } from '@/shared/lib/error-message'
import { ApiError } from '@/shared/lib/http'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { useConfirm } from '@/shared/ui/use-confirm'
import { Card, CardTitle } from '@/shared/ui/card'
import { FormField } from '@/shared/ui/form-field'
import { Input, Textarea } from '@/shared/ui/input'
import { Badge, PageHeader, selectClass } from '@/shared/ui/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'

import type { Community, CommunityInput } from '../../domain/community'
import { AuthorLine } from '../components'
import { useCommunities, useCommunity, useCommunityActions, useCommunityMembers, useJoinRequests, useTopics } from '../hooks'

function CommunityForm({ initial, onDone }: { initial?: Community; onDone?: (c: Community) => void }) {
  const { t } = useTranslation()
  const { save } = useCommunityActions()
  const [form, setForm] = useState<CommunityInput>({
    name: initial?.name ?? '', description: initial?.description ?? '', visibility: initial?.visibility ?? 'open',
    managerEmail: '',
  })
  const errors = save.error instanceof ApiError ? save.error.fieldErrors() : {}
  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    // e-mail du responsable laissé vide à la modification : responsable inchangé
    const managerEmail = form.managerEmail?.trim() ? form.managerEmail : initial ? undefined : ''
    save.mutate({ id: initial?.id, input: { ...form, managerEmail, archived: initial?.archived } }, {
      onSuccess: (c) => { if (!initial) setForm({ name: '', description: '', visibility: 'open', managerEmail: '' }); onDone?.(c) },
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
      <FormField label={t('spaces.manager')} hint={initial?.manager ? t('spaces.managerCurrent', { name: initial.manager.fullName }) : t('spaces.managerHint')}
        error={errors.manager_email}>
        <Input type="email" value={form.managerEmail ?? ''} onChange={(e) => setForm({ ...form, managerEmail: e.target.value })} />
      </FormField>
      <Button type="submit" loading={save.isPending}>{initial ? t('common.save') : <><Plus className="size-4" aria-hidden />{t('spaces.create')}</>}</Button>
    </form>
  )
}

/** Adhésion : demande EN ATTENTE validée par un administrateur ; un refus est définitif. */
function JoinButton({ c }: { c: Community }) {
  const { t } = useTranslation()
  const { join, leave } = useCommunityActions()
  const confirm = useConfirm()
  if (c.isMember) {
    return (
      <Button size="sm" variant="outline" loading={leave.isPending}
        onClick={() => void confirm(t('spaces.leaveConfirm', { name: c.name }), { danger: false }).then((ok) => ok && leave.mutate(c.id))}>
        {t('spaces.leave')}
      </Button>
    )
  }
  if (c.membershipStatus === 'pending') return <Badge tone="warning"><Clock className="size-3.5" aria-hidden />{t('spaces.pending')}</Badge>
  if (c.membershipStatus === 'rejected') return <Badge tone="danger">{t('spaces.rejected')}</Badge>
  if (c.visibility === 'closed' || c.archived) return null
  return <Button size="sm" variant="accent" loading={join.isPending} onClick={() => join.mutate(c.id)}>{t('spaces.requestJoin')}</Button>
}

function SpaceImage({ c, size = 'size-12' }: { c: Community; size?: string }) {
  if (!c.imageVersion) {
    return <span aria-hidden className={`grid ${size} shrink-0 place-items-center rounded-xl bg-accent/15 text-lg font-extrabold text-accent`}>{c.name.slice(0, 1).toUpperCase()}</span>
  }
  return <img src={`/api/v1/community/communities/${c.id}/image/?v=${c.imageVersion}`} alt="" className={`${size} shrink-0 rounded-xl object-cover`} />
}

function SpaceBadges({ c }: { c: Community }) {
  const { t } = useTranslation()
  return (
    <>
      {c.visibility === 'closed' && <Badge><Lock className="size-3.5" aria-hidden />{t('spaces.closed')}</Badge>}
      {c.archived && <Badge tone="warning"><Archive className="size-3.5" aria-hidden />{t('spaces.archived')}</Badge>}
      {c.isMember && <Badge tone="success">{t('spaces.member')}</Badge>}
      {c.canManage && c.pendingCount > 0 && <Badge tone="warning">{t('spaces.pendingCount', { count: c.pendingCount })}</Badge>}
    </>
  )
}

export function CommunitiesPage() {
  const { t } = useTranslation()
  const list = useCommunities()
  const { data: user } = useCurrentUser()
  const isStaff = !!user && hasRole(user, 'mentor', 'admin')
  return (
    <div className="space-y-6">
      <PageHeader title={t('spaces.title')} intro={t('spaces.intro')}
        actions={
          <>
            {isStaff && <Button asChild variant="outline"><Link to="/communautes/demandes">{hasRole(user, 'admin') ? t('spaces.req.review') : t('spaces.req.myRequests')}</Link></Button>}
            {isStaff && !hasRole(user, 'admin') && <Button asChild><Link to="/communautes/proposer">{t('spaces.req.propose')}</Link></Button>}
            <Button asChild variant="outline"><Link to="/communaute">{t('community.title')}</Link></Button>
          </>
        } />
      <AdminCreate />
      {list.isPending ? <LoadingState /> : list.isError ? <ErrorState message={errorMessage(list.error, t)} onRetry={() => void list.refetch()} /> :
        list.data.length === 0 ? <EmptyState title={t('spaces.empty')} /> : (
          <ul className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {list.data.map((c) => (
              <li key={c.id}>
                <Card className="flex h-full flex-col gap-3 p-4">
                  <div className="flex flex-wrap gap-2"><SpaceBadges c={c} /></div>
                  <div className="flex items-center gap-3">
                    <SpaceImage c={c} />
                    <Link to={`/communautes/${c.id}`} className="text-lg font-bold hover:text-accent">{c.name}</Link>
                  </div>
                  {c.manager && <p className="text-xs text-muted-foreground">{t('spaces.managedBy', { name: c.manager.fullName })}</p>}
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

/** Demandes d'adhésion EN ATTENTE : l'administrateur accepte ou refuse. */
function JoinRequests({ c }: { c: Community }) {
  const { t, i18n } = useTranslation()
  const requests = useJoinRequests(c.id, c.canManage)
  const { decide } = useCommunityActions()
  if (!c.canManage) return null
  return (
    <Card className="space-y-3">
      <CardTitle>{t('spaces.requests', { count: requests.data?.length ?? 0 })}</CardTitle>
      {decide.isError && <Alert tone="error">{errorMessage(decide.error, t)}</Alert>}
      {requests.isPending ? <LoadingState /> : (requests.data ?? []).length === 0 ? (
        <p className="text-sm text-muted-foreground">{t('spaces.noRequests')}</p>
      ) : (
        <ul className="divide-y divide-border">
          {(requests.data ?? []).map((r) => (
            <li key={r.user.id ?? r.user.fullName} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <div>
                <AuthorLine author={r.user} />
                <p className="text-xs text-muted-foreground">{new Date(r.requestedAt).toLocaleDateString(i18n.language)}</p>
              </div>
              <div className="flex gap-1">
                <Button size="sm" variant="accent" disabled={decide.isPending}
                  onClick={() => decide.mutate({ id: c.id, userId: r.user.id!, approve: true })}>
                  <Check className="size-4" aria-hidden />{t('spaces.approve')}
                </Button>
                <Button size="sm" variant="outline" disabled={decide.isPending}
                  onClick={() => decide.mutate({ id: c.id, userId: r.user.id!, approve: false })}>
                  <X className="size-4" aria-hidden />{t('spaces.reject')}
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

function ImageUpload({ c }: { c: Community }) {
  const { t } = useTranslation()
  const { setImage } = useCommunityActions()
  const [error, setError] = useState<string | null>(null)
  const onFile = (e: ChangeEvent<HTMLInputElement>) => {
    setError(null)
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    if (!/^image\/(png|jpeg|webp|gif)$/.test(file.type)) return setError(t('profile.avatarFormat'))
    if (file.size > 2 * 1024 * 1024) return setError(t('profile.avatarTooBig'))
    const reader = new FileReader()
    reader.onload = () => setImage.mutate({ id: c.id, dataUrl: String(reader.result) })
    reader.readAsDataURL(file)
  }
  return (
    <div className="flex items-center gap-3">
      <SpaceImage c={c} size="size-16" />
      <Button asChild variant="outline" size="sm">
        <label className="cursor-pointer">
          <ImageUp className="size-4" aria-hidden />{setImage.isPending ? t('common.loading') : t('spaces.image')}
          <input type="file" accept="image/png,image/jpeg,image/webp,image/gif" className="sr-only" onChange={onFile} />
        </label>
      </Button>
      {(error ?? (setImage.isError ? errorMessage(setImage.error, t) : null)) && (
        <Alert tone="error">{error ?? errorMessage(setImage.error, t)}</Alert>
      )}
    </div>
  )
}

function ManagePanel({ c }: { c: Community }) {
  const { t } = useTranslation()
  const confirm = useConfirm()
  const navigate = useNavigate()
  const { save, remove } = useCommunityActions()
  if (!c.canManage) return null
  return (
    <Card className="space-y-4">
      <CardTitle>{t('spaces.manage')}</CardTitle>
      <ImageUpload c={c} />
      <CommunityForm initial={c} />
      <div className="flex flex-wrap gap-2 border-t border-border pt-4">
        <Button variant="outline" size="sm" loading={save.isPending}
          onClick={() => save.mutate({ id: c.id, input: { name: c.name, description: c.description, visibility: c.visibility, archived: !c.archived } })}>
          <Archive className="size-4" aria-hidden />{c.archived ? t('spaces.unarchive') : t('spaces.archive')}
        </Button>
        <Button variant="ghost" size="sm" loading={remove.isPending}
          onClick={() => void confirm(t('spaces.deleteConfirm')).then((ok) => ok && remove.mutate(c.id, { onSuccess: () => navigate('/communautes') }))}>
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
        <div className="flex items-center gap-3">
          <SpaceImage c={c} size="size-14" />
          {c.manager && <p className="text-sm text-muted-foreground">{t('spaces.managedBy', { name: c.manager.fullName })}</p>}
        </div>
        <PageHeader title={c.name} intro={c.description || undefined}
          actions={<>
            <JoinButton c={c} />
            {canPost && <Button asChild variant="accent" size="sm"><Link to={`/communaute/nouveau?c=${c.id}`}><Plus className="size-4" aria-hidden />{t('spaces.post')}</Link></Button>}
          </>} />
      </header>
      {!c.isMember && !c.canManage && c.visibility === 'open' && !c.archived && (
        <Alert>{c.membershipStatus === 'pending' ? t('spaces.pendingHelp') : c.membershipStatus === 'rejected' ? t('spaces.rejectedHelp') : t('spaces.joinToPost')}</Alert>
      )}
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
          <JoinRequests c={c} />
          <ManagePanel c={c} />
          <Members c={c} />
        </aside>
      </div>
    </div>
  )
}
