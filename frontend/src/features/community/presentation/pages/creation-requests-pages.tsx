import { Check, Clock, Send, X } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom'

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

import type { ApprovalStatus, Community, CommunityRequestInput } from '../../domain/community'
import { useCommunity, useCreationRequestActions, useCreationRequests } from '../hooks'

const EMPTY: CommunityRequestInput = { name: '', description: '', visibility: 'open', category: '', objective: '', rules: '' }

function statusTone(status: ApprovalStatus): 'warning' | 'success' | 'danger' {
  return status === 'approved' ? 'success' : status === 'rejected' ? 'danger' : 'warning'
}

function StatusBadge({ status }: { status: ApprovalStatus }) {
  const { t } = useTranslation()
  return <Badge tone={statusTone(status)}>{t(`spaces.req.status.${status}`)}</Badge>
}

/** Formulaire de demande de création (professeurs et administrateurs) ; sert aussi à modifier une demande en attente. */
export function RequestCommunityPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { id } = useParams()
  const { data: user } = useCurrentUser()
  const existing = useCommunity(id ?? '')
  const { submit, update } = useCreationRequestActions()
  const editing = !!id
  const initial = editing && existing.data ? existing.data : undefined
  const [form, setForm] = useState<CommunityRequestInput | null>(null)
  const value = form ?? (initial
    ? { name: initial.name, description: initial.description, visibility: initial.visibility, category: initial.category, objective: initial.objective, rules: initial.rules }
    : EMPTY)
  const set = (patch: Partial<CommunityRequestInput>) => setForm({ ...value, ...patch })

  if (user && !hasRole(user, 'mentor', 'admin')) return <Navigate to="/communautes" replace />
  if (editing && existing.isPending) return <LoadingState />
  if (editing && existing.isError) return <ErrorState message={errorMessage(existing.error, t)} />

  const mutation = editing ? update : submit
  const errors = mutation.error instanceof ApiError ? mutation.error.fieldErrors() : {}
  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    const done = (c: Community) => navigate(c.isPublished ? `/communautes/${c.id}` : '/communautes/demandes', { replace: true })
    if (editing && id) update.mutate({ id, input: value }, { onSuccess: done })
    else submit.mutate(value, { onSuccess: done })
  }

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <PageHeader title={editing ? t('spaces.req.editTitle') : t('spaces.req.propose')} intro={t('spaces.req.proposeIntro')}
        actions={<Button asChild variant="outline"><Link to="/communautes/demandes">{t('spaces.req.myRequests')}</Link></Button>} />
      <div className="grid gap-5 lg:grid-cols-[3fr_2fr]">
        <Card>
          <form noValidate onSubmit={onSubmit} className="space-y-3">
            {mutation.isError && <Alert tone="error">{errorMessage(mutation.error, t)}</Alert>}
            <FormField label={t('spaces.name')} error={errors.name}>
              <Input value={value.name} maxLength={80} onChange={(e) => set({ name: e.target.value })} />
            </FormField>
            <FormField label={t('spaces.req.category')} hint={t('spaces.req.categoryHint')} error={errors.category}>
              <Input value={value.category} maxLength={50} onChange={(e) => set({ category: e.target.value })} />
            </FormField>
            <FormField label={t('spaces.req.objective')} hint={t('spaces.req.objectiveHint')} error={errors.objective}>
              <Input value={value.objective} maxLength={300} onChange={(e) => set({ objective: e.target.value })} />
            </FormField>
            <FormField label={t('spaces.description')} error={errors.description}>
              <Textarea rows={3} maxLength={500} value={value.description} onChange={(e) => set({ description: e.target.value })} />
            </FormField>
            <FormField label={t('spaces.req.rules')} hint={t('spaces.req.rulesHint')} error={errors.rules}>
              <Textarea rows={4} maxLength={2000} value={value.rules} onChange={(e) => set({ rules: e.target.value })} />
            </FormField>
            <FormField label={t('spaces.visibility')} hint={t(`spaces.visibilityHelp.${value.visibility}`)}>
              <select className={`${selectClass} w-full`} value={value.visibility} onChange={(e) => set({ visibility: e.target.value as CommunityRequestInput['visibility'] })}>
                <option value="open">{t('spaces.open')}</option>
                <option value="closed">{t('spaces.closed')}</option>
              </select>
            </FormField>
            <Button type="submit" loading={mutation.isPending}>
              {editing ? t('common.save') : <><Send className="size-4" aria-hidden />{t('spaces.req.submit')}</>}
            </Button>
          </form>
        </Card>
        <div className="space-y-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{t('spaces.req.preview')}</p>
          <Card className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              {value.category && <Badge tone="accent">{value.category}</Badge>}
              <Badge>{t(`spaces.${value.visibility}`)}</Badge>
            </div>
            <CardTitle>{value.name || t('spaces.name')}</CardTitle>
            {value.objective && <p className="text-sm font-medium">{value.objective}</p>}
            {value.description && <p className="text-sm text-muted-foreground">{value.description}</p>}
            {value.rules && <p className="whitespace-pre-wrap text-xs text-muted-foreground">{value.rules}</p>}
          </Card>
        </div>
      </div>
    </div>
  )
}

/** Décision administrative sur une demande en attente : approuver, ou refuser avec un motif obligatoire. */
function AdminDecision({ c }: { c: Community }) {
  const { t } = useTranslation()
  const { decide } = useCreationRequestActions()
  const confirm = useConfirm()
  const [rejecting, setRejecting] = useState(false)
  const [reason, setReason] = useState('')
  const [missing, setMissing] = useState(false)
  const reject = () => {
    if (!reason.trim()) { setMissing(true); return }
    decide.mutate({ id: c.id, approve: false, reason }, { onSuccess: () => setRejecting(false) })
  }
  if (rejecting) {
    return (
      <div className="space-y-2">
        <FormField label={t('spaces.req.rejectReason')} error={missing ? t('spaces.req.rejectReasonRequired') : undefined}>
          <Textarea rows={2} maxLength={500} value={reason} onChange={(e) => { setReason(e.target.value); setMissing(false) }} />
        </FormField>
        <div className="flex gap-2">
          <Button size="sm" variant="danger" loading={decide.isPending} onClick={reject}>{t('spaces.req.reject')}</Button>
          <Button size="sm" variant="ghost" onClick={() => setRejecting(false)}>{t('common.cancel')}</Button>
        </div>
      </div>
    )
  }
  return (
    <div className="flex flex-wrap gap-2">
      <Button size="sm" variant="success" loading={decide.isPending}
        onClick={() => void confirm(t('spaces.req.approveConfirm', { name: c.name }), { danger: false }).then((ok) => ok && decide.mutate({ id: c.id, approve: true }))}>
        <Check className="size-4" aria-hidden />{t('spaces.req.approve')}
      </Button>
      <Button size="sm" variant="outline" onClick={() => setRejecting(true)}><X className="size-4" aria-hidden />{t('spaces.req.reject')}</Button>
    </div>
  )
}

function RequestCard({ c, isAdmin }: { c: Community; isAdmin: boolean }) {
  const { t } = useTranslation()
  return (
    <Card className="space-y-2.5">
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge status={c.approvalStatus} />
        {c.category && <Badge tone="accent">{c.category}</Badge>}
        <Badge>{t(`spaces.${c.visibility}`)}</Badge>
      </div>
      <CardTitle>{c.name}</CardTitle>
      {c.objective && <p className="text-sm font-medium">{c.objective}</p>}
      {c.description && <p className="text-sm text-muted-foreground">{c.description}</p>}
      {c.requestedBy && <p className="text-xs text-muted-foreground">{t('spaces.req.requestedBy', { name: c.requestedBy.fullName })}</p>}
      {c.approvalStatus === 'rejected' && c.rejectionReason && (
        <Alert tone="warning">{t('spaces.req.rejectedReason', { reason: c.rejectionReason })}</Alert>
      )}
      <div className="flex flex-wrap items-center gap-2 pt-1">
        {isAdmin && c.approvalStatus === 'pending' && <AdminDecision c={c} />}
        {c.canEditRequest && !isAdmin && (
          <Button asChild size="sm" variant="outline"><Link to={`/communautes/demandes/${c.id}/modifier`}>{t('spaces.req.edit')}</Link></Button>
        )}
        {c.isPublished && (
          <Button asChild size="sm" variant="ghost"><Link to={`/communautes/${c.id}`}>{t('spaces.title')}</Link></Button>
        )}
      </div>
    </Card>
  )
}

const FILTERS: { key: ApprovalStatus | 'all'; label: string }[] = [
  { key: 'pending', label: 'spaces.req.filterPending' },
  { key: 'approved', label: 'spaces.req.filterApproved' },
  { key: 'rejected', label: 'spaces.req.filterRejected' },
  { key: 'all', label: 'spaces.req.filterAll' },
]

/** Liste des demandes : l'administrateur examine toutes les demandes, un professeur suit les siennes. */
export function CommunityRequestsPage() {
  const { t } = useTranslation()
  const { data: user } = useCurrentUser()
  const isAdmin = !!user && hasRole(user, 'admin')
  const [status, setStatus] = useState<ApprovalStatus | 'all'>('pending')
  const list = useCreationRequests(status, !!user)

  if (user && !hasRole(user, 'mentor', 'admin')) return <Navigate to="/communautes" replace />

  return (
    <div className="space-y-5">
      <PageHeader title={isAdmin ? t('spaces.req.review') : t('spaces.req.myRequests')}
        intro={isAdmin ? t('spaces.req.reviewIntro') : undefined}
        actions={<Button asChild><Link to="/communautes/proposer"><Clock className="size-4" aria-hidden />{t('spaces.req.propose')}</Link></Button>} />
      <div className="seg flex flex-wrap gap-1">
        {FILTERS.map((f) => (
          <Button key={f.key} size="sm" variant={status === f.key ? 'primary' : 'ghost'} onClick={() => setStatus(f.key)}>{t(f.label)}</Button>
        ))}
      </div>
      {list.isPending ? <LoadingState /> : list.isError ? <ErrorState message={errorMessage(list.error, t)} onRetry={() => void list.refetch()} /> :
        list.data.length === 0 ? <EmptyState title={isAdmin ? t('spaces.req.noneAdmin') : t('spaces.req.noneMine')} /> : (
          <ul className="grid gap-4 md:grid-cols-2">
            {list.data.map((c) => <li key={c.id}><RequestCard c={c} isAdmin={isAdmin} /></li>)}
          </ul>
        )}
    </div>
  )
}
