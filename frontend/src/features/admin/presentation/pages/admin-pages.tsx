import { AlertTriangle, ExternalLink, FileClock, GraduationCap, Settings, ShieldCheck, Users } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { errorMessage } from '@/shared/lib/error-message'
import { formatDate } from '@/shared/lib/format'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { Card, CardTitle } from '@/shared/ui/card'
import { Input } from '@/shared/ui/input'
import { Badge, PageHeader, Stat, selectClass } from '@/shared/ui/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'

import { useAudit, useDashboard, useReports, useResolve, useSaveSettings, useSettings } from '../hooks'

function WeekChart({ days }: { days: { day: string; count: number }[] }) {
  const { t, i18n } = useTranslation()
  const max = Math.max(1, ...days.map((d) => d.count))
  return (
    <figure className="space-y-2">
      <figcaption className="text-sm font-bold">{t('admin.dashboard.week')}</figcaption>
      <div className="flex h-36 items-end gap-2" aria-hidden>
        {days.map((d) => (
          <div key={d.day} className="flex flex-1 flex-col items-center gap-1">
            <span className="text-xs tabular-nums text-muted-foreground">{d.count}</span>
            <div className="w-full rounded-t bg-accent" style={{ height: `${Math.max(4, (100 * d.count) / max)}%` }} />
            <span className="text-[10px] text-muted-foreground">{new Date(d.day).toLocaleDateString(i18n.language, { weekday: 'short' })}</span>
          </div>
        ))}
      </div>
      <table className="sr-only">
        <tbody>{days.map((d) => <tr key={d.day}><th scope="row">{d.day}</th><td>{d.count}</td></tr>)}</tbody>
      </table>
    </figure>
  )
}

export function AdminDashboardPage() {
  const { t } = useTranslation()
  const dash = useDashboard()
  const links = [
    { to: '/admin/utilisateurs', icon: Users, label: t('nav.users') },
    { to: '/admin/professeurs', icon: GraduationCap, label: t('tracking.teachersTitle') },
    { to: '/moderation', icon: ShieldCheck, label: t('moderation.title') },
    { to: '/admin/journal', icon: FileClock, label: t('admin.audit.title') },
    { to: '/admin/reglages', icon: Settings, label: t('admin.settings.title') },
  ]
  return (
    <div className="space-y-6">
      <PageHeader title={t('admin.dashboard.title')} intro={t('dashboard.adminIntro')}
        actions={dash.data?.djangoAdmin && <Button asChild variant="outline"><a href="/django-admin/"><ExternalLink className="size-4" aria-hidden />{t('admin.djangoAdmin')}</a></Button>} />
      {dash.isPending ? <LoadingState /> : dash.isError ? <ErrorState message={errorMessage(dash.error, t)} onRetry={() => void dash.refetch()} /> : (
        <>
          {dash.data.openReports > 0 && (
            <Alert tone="error"><Link to="/moderation" className="font-semibold underline">{t('admin.dashboard.openReports', { count: dash.data.openReports })}</Link></Alert>
          )}
          {(dash.data.usersByStatus.pending ?? 0) > 0 && (
            <Alert><Link to="/admin/utilisateurs" className="font-semibold underline">{t('admin.dashboard.pending', { count: dash.data.usersByStatus.pending })}</Link></Alert>
          )}
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label={t('roles.student')} value={dash.data.usersByRole.student ?? 0} />
            <Stat label={t('roles.mentor')} value={dash.data.usersByRole.mentor ?? 0} />
            <Stat label={t('admin.dashboard.onlineNow')} value={dash.data.onlineNow} />
            <Stat label={t('admin.dashboard.activeToday')} value={dash.data.activeToday} />
            <Stat label={t('admin.dashboard.published')} value={dash.data.exercisesByStatus.published ?? 0} />
            <Stat label={t('admin.dashboard.submissions7d')} value={dash.data.submissions7d} />
            <Stat label={t('admin.dashboard.average7d')} value={dash.data.averageScore7d === null ? '—' : `${dash.data.averageScore7d} %`} />
            <Stat label={t('admin.dashboard.community')} value={`${dash.data.topics} / ${dash.data.projectsPublished}`} />
          </div>
          <Card><WeekChart days={dash.data.dailySubmissions} /></Card>
        </>
      )}
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {links.map(({ to, icon: Icon, label }) => (
          <li key={to}><Link to={to} className="block rounded-card"><Card className="flex items-center gap-2 p-4 font-semibold hover:border-accent"><Icon className="size-5 text-accent" aria-hidden />{label}</Card></Link></li>
        ))}
      </ul>
    </div>
  )
}

export function ModerationPage() {
  const { t, i18n } = useTranslation()
  const [status, setStatus] = useState('open')
  const reports = useReports(status)
  const resolve = useResolve()
  return (
    <div className="space-y-6">
      <PageHeader title={t('moderation.title')} intro={t('moderation.intro')} />
      <select aria-label={t('users.status')} className={selectClass} value={status} onChange={(e) => setStatus(e.target.value)}>
        {['open', 'resolved', 'dismissed'].map((s) => <option key={s} value={s}>{t(`moderation.status.${s}`)}</option>)}
      </select>
      {resolve.isError && <Alert tone="error">{errorMessage(resolve.error, t)}</Alert>}
      {reports.isPending ? <LoadingState /> : reports.isError ? <ErrorState message={errorMessage(reports.error, t)} onRetry={() => void reports.refetch()} /> :
        reports.data.length === 0 ? <EmptyState title={t('moderation.empty')} /> : (
          <ul className="space-y-3">
            {reports.data.map((r) => (
              <li key={r.id}>
                <Card className="space-y-3 p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="warning"><AlertTriangle className="size-3.5" aria-hidden />{t(`moderation.target.${r.targetType}`)}</Badge>
                    <span className="text-xs text-muted-foreground">{formatDate(r.createdAt, i18n.language, true)}</span>
                    {r.content?.hidden && <Badge tone="danger">{t('community.hidden')}</Badge>}
                  </div>
                  <p className="text-sm"><span className="font-semibold">{t('moderation.reason')} :</span> {r.reason}</p>
                  {r.content ? (
                    <blockquote className="rounded-lg border-l-4 border-border bg-surface-muted p-3 text-sm">
                      <p className="whitespace-pre-wrap break-words">{r.content.excerpt}</p>
                      <footer className="mt-1 text-xs text-muted-foreground">— {r.content.author} · <Link className="text-accent" to={r.content.link}>{t('moderation.open')}</Link></footer>
                    </blockquote>
                  ) : <p className="text-sm text-muted-foreground">{t('moderation.gone')}</p>}
                  {r.status === 'open' ? (
                    <div className="flex gap-2">
                      <Button size="sm" variant="danger" loading={resolve.isPending} onClick={() => resolve.mutate({ id: r.id, decision: 'hide' })}>{t('moderation.hide')}</Button>
                      <Button size="sm" variant="outline" loading={resolve.isPending} onClick={() => resolve.mutate({ id: r.id, decision: 'dismiss' })}>{t('moderation.dismiss')}</Button>
                    </div>
                  ) : <p className="text-xs text-muted-foreground">{t(`moderation.status.${r.status}`)} · {formatDate(r.resolvedAt, i18n.language, true)}</p>}
                </Card>
              </li>
            ))}
          </ul>
        )}
    </div>
  )
}

export function AuditPage() {
  const { t, i18n } = useTranslation()
  const [action, setAction] = useState('')
  const [offset, setOffset] = useState(0)
  const audit = useAudit(action, offset)
  return (
    <div className="space-y-6">
      <PageHeader title={t('admin.audit.title')} intro={t('admin.audit.intro')} />
      <Input type="search" aria-label={t('admin.audit.filter')} placeholder={t('admin.audit.filter')} value={action} onChange={(e) => { setAction(e.target.value); setOffset(0) }} />
      {audit.isPending ? <LoadingState /> : audit.isError ? <ErrorState message={errorMessage(audit.error, t)} onRetry={() => void audit.refetch()} /> :
        audit.data.results.length === 0 ? <EmptyState title={t('admin.audit.empty')} /> : (
          <>
            <Card className="overflow-x-auto p-0">
              <table className="w-full min-w-[640px] text-sm">
                <thead className="bg-surface-muted text-left text-xs uppercase tracking-wide text-muted-foreground">
                  <tr>
                    <th scope="col" className="px-4 py-3">{t('exercises.date')}</th>
                    <th scope="col" className="px-4 py-3">{t('admin.audit.actor')}</th>
                    <th scope="col" className="px-4 py-3">{t('admin.audit.action')}</th>
                    <th scope="col" className="px-4 py-3">{t('admin.audit.detail')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {audit.data.results.map((a, i) => (
                    <tr key={`${a.createdAt}-${i}`}>
                      <td className="whitespace-nowrap px-4 py-3">{formatDate(a.createdAt, i18n.language, true)}</td>
                      <td className="px-4 py-3">{a.actorEmail || '—'}</td>
                      <td className="px-4 py-3"><code className="text-xs">{a.action}</code></td>
                      <td className="px-4 py-3 text-muted-foreground">{a.detail}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
            <div className="flex justify-between">
              <Button variant="outline" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 50))}>{t('users.previous')}</Button>
              <Button variant="outline" disabled={offset + 50 >= audit.data.count} onClick={() => setOffset(offset + 50)}>{t('users.next')}</Button>
            </div>
          </>
        )}
    </div>
  )
}

export function SettingsPage() {
  const { t } = useTranslation()
  const settings = useSettings()
  const save = useSaveSettings()
  const dash = useDashboard()
  if (settings.isPending) return <LoadingState />
  if (settings.isError) return <ErrorState message={errorMessage(settings.error, t)} onRetry={() => void settings.refetch()} />
  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <PageHeader title={t('admin.settings.title')} />
      <Card className="space-y-4">
        <CardTitle>{t('admin.settings.registration')}</CardTitle>
        <label className="flex items-start gap-3">
          <input type="checkbox" className="mt-1 size-4" checked={settings.data.requireRegistrationApproval}
            onChange={(e) => save.mutate({ requireRegistrationApproval: e.target.checked })} />
          <span>
            <span className="font-semibold">{t('admin.settings.approval')}</span>
            <span className="block text-sm text-muted-foreground">{t('admin.settings.approvalHelp')}</span>
          </span>
        </label>
        {save.isSuccess && <Alert tone="success">{t('common.saved')}</Alert>}
        {save.isError && <Alert tone="error">{errorMessage(save.error, t)}</Alert>}
      </Card>
      {dash.data?.djangoAdmin && <Card className="space-y-2">
        <CardTitle>{t('admin.djangoAdmin')}</CardTitle>
        <p className="text-sm text-muted-foreground">{t('admin.djangoAdminHelp')}</p>
        <Button asChild variant="outline"><a href="/django-admin/"><ExternalLink className="size-4" aria-hidden />/django-admin/</a></Button>
      </Card>}
    </div>
  )
}
