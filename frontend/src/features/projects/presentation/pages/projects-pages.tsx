import { ExternalLink, EyeOff, GitBranch, MessageSquare, Pencil, Plus, Star, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { AuthorLine, PlainText, ReportButton } from '@/features/community/presentation/components'
import { cn } from '@/shared/lib/cn'
import { errorMessage } from '@/shared/lib/error-message'
import { ApiError } from '@/shared/lib/http'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { useConfirm } from '@/shared/ui/use-confirm'
import { Card } from '@/shared/ui/card'
import { FormField } from '@/shared/ui/form-field'
import { Input, Textarea } from '@/shared/ui/input'
import { Badge, PageHeader, pageTitleClass } from '@/shared/ui/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'

import { safeUrl, type ProjectSummary } from '../../domain/project'
import { useProject, useProjectActions, useProjects, useSaveProject } from '../hooks'

const PAGE = 20

function ProjectCard({ p }: { p: ProjectSummary }) {
  const { t } = useTranslation()
  return (
    <Card className="flex h-full flex-col gap-3 p-4 transition-colors hover:border-accent">
      <div className="flex flex-wrap gap-2">
        {p.status === 'draft' && <Badge>{t('projects.draft')}</Badge>}
        {p.hidden && <Badge tone="danger">{t('community.hidden')}</Badge>}
      </div>
      <Link to={`/projets/${p.id}`} className="text-lg font-bold hover:text-accent">{p.title}</Link>
      <p className="text-sm text-muted-foreground">{p.summary}</p>
      <div className="flex flex-wrap gap-1">{p.tech.map((x) => <Badge key={x} tone="accent">{x}</Badge>)}</div>
      <div className="mt-auto flex items-center justify-between">
        <AuthorLine author={p.owner} />
        <span className="flex items-center gap-3 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1"><Star className={cn('size-3.5', p.starred && 'fill-amber-400 text-amber-400')} aria-hidden />{p.starCount}</span>
          <span className="inline-flex items-center gap-1"><MessageSquare className="size-3.5" aria-hidden />{p.feedbackCount}</span>
        </span>
      </div>
    </Card>
  )
}

export function ProjectsPage() {
  const { t } = useTranslation()
  const [search, setSearch] = useState('')
  const [tech, setTech] = useState('')
  const [mine, setMine] = useState(false)
  const [offset, setOffset] = useState(0)
  const list = useProjects(search, tech, mine, offset)
  return (
    <div className="space-y-6">
      <PageHeader title={t('projects.title')} intro={t('projects.intro')}
        actions={<Button asChild variant="accent"><Link to="/projets/nouveau"><Plus className="size-4" aria-hidden />{t('projects.new')}</Link></Button>} />
      <div className="grid gap-2 sm:grid-cols-[1fr_14rem_auto] sm:items-center">
        <Input type="search" aria-label={t('projects.search')} placeholder={t('projects.search')} value={search} onChange={(e) => { setSearch(e.target.value); setOffset(0) }} />
        <Input aria-label={t('projects.tech')} placeholder={t('projects.techFilter')} value={tech} onChange={(e) => { setTech(e.target.value); setOffset(0) }} />
        <label className="inline-flex items-center gap-2 text-sm">
          <input type="checkbox" className="size-4" checked={mine} onChange={(e) => { setMine(e.target.checked); setOffset(0) }} />{t('projects.mine')}
        </label>
      </div>
      {list.isPending ? <LoadingState /> : list.isError ? <ErrorState message={errorMessage(list.error, t)} onRetry={() => void list.refetch()} /> :
        list.data.results.length === 0 ? <EmptyState title={t('projects.empty')} /> : (
          <>
            <ul className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {list.data.results.map((p) => <li key={p.id}><ProjectCard p={p} /></li>)}
            </ul>
            {list.data.count > PAGE && (
              <div className="flex justify-between">
                <Button variant="outline" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>{t('users.previous')}</Button>
                <Button variant="outline" disabled={offset + PAGE >= list.data.count} onClick={() => setOffset(offset + PAGE)}>{t('users.next')}</Button>
              </div>
            )}
          </>
        )}
    </div>
  )
}

export function ProjectPage() {
  const { t } = useTranslation()
  const confirm = useConfirm()
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const project = useProject(id)
  const actions = useProjectActions(id)
  const [feedback, setFeedback] = useState('')
  if (project.isPending) return <LoadingState />
  if (project.isError) return <ErrorState message={errorMessage(project.error, t)} onRetry={() => void project.refetch()} />
  const p = project.data
  const repo = safeUrl(p.repoUrl)
  const demo = safeUrl(p.demoUrl)
  const error = actions.publish.error ?? actions.hide.error ?? actions.remove.error ?? actions.star.error ?? actions.deleteFeedback.error
  const onFeedback = (e: FormEvent) => {
    e.preventDefault()
    if (feedback.trim()) actions.addFeedback.mutate(feedback, { onSuccess: () => setFeedback('') })
  }
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <Link to="/projets" className="text-sm font-semibold text-accent">← {t('projects.title')}</Link>
      {error && <Alert tone="error">{errorMessage(error, t)}</Alert>}
      <header className="space-y-3">
        <div className="flex flex-wrap gap-2">
          {p.status === 'draft' && <Badge>{t('projects.draft')}</Badge>}
          {p.hidden && <Badge tone="danger">{t('community.hiddenByModeration')}</Badge>}
        </div>
        <h1 className={pageTitleClass}>{p.title}</h1>
        <p className="text-lg text-muted-foreground">{p.summary}</p>
        <AuthorLine author={p.owner} date={p.updatedAt} />
        <div className="flex flex-wrap gap-1">{p.tech.map((x) => <Badge key={x} tone="accent">{x}</Badge>)}</div>
        <div className="flex flex-wrap gap-2">
          {repo && <Button asChild variant="outline" size="sm"><a href={repo} target="_blank" rel="noopener noreferrer nofollow"><GitBranch className="size-4" aria-hidden />{t('projects.repo')}</a></Button>}
          {demo && <Button asChild variant="outline" size="sm"><a href={demo} target="_blank" rel="noopener noreferrer nofollow"><ExternalLink className="size-4" aria-hidden />{t('projects.demo')}</a></Button>}
          {p.status === 'published' && (
            <Button variant="outline" size="sm" aria-pressed={p.starred} onClick={() => actions.star.mutate()}>
              <Star className={cn('size-4', p.starred && 'fill-amber-400 text-amber-400')} aria-hidden />{p.starCount}
            </Button>
          )}
        </div>
      </header>
      {p.description && <Card><PlainText text={p.description} /></Card>}
      <div className="flex flex-wrap gap-1">
        {p.canEdit && (
          <>
            <Button size="sm" onClick={() => actions.publish.mutate(p.status !== 'published')}>{p.status === 'published' ? t('projects.unpublish') : t('projects.publish')}</Button>
            <Button asChild size="sm" variant="outline"><Link to={`/projets/${p.id}/modifier`}><Pencil className="size-3.5" aria-hidden />{t('exercises.edit')}</Link></Button>
            <Button size="sm" variant="ghost" onClick={() => void confirm(t('projects.deleteConfirm')).then((ok) => ok && actions.remove.mutate(undefined, { onSuccess: () => navigate('/projets') }))}>
              <Trash2 className="size-3.5" aria-hidden />{t('exercises.deleteTest')}
            </Button>
          </>
        )}
        {p.canModerate && (
          <Button size="sm" variant="ghost" onClick={() => actions.hide.mutate(!p.hidden)}><EyeOff className="size-3.5" aria-hidden />{p.hidden ? t('moderation.unhide') : t('moderation.hide')}</Button>
        )}
        {!p.canEdit && <ReportButton targetType="project" targetId={p.id} />}
      </div>
      <section aria-labelledby="feedback" className="space-y-3">
        <h2 id="feedback" className="text-lg font-bold">{t('projects.feedback', { count: p.feedback.length })}</h2>
        <ul className="space-y-3">
          {p.feedback.map((f) => (
            <li key={f.id}>
              <Card className="space-y-2 p-4">
                <AuthorLine author={f.author} date={f.createdAt} />
                <PlainText text={f.body} className="text-sm" />
                <div className="flex gap-1">
                  {f.canDelete && <Button size="sm" variant="ghost" onClick={() => actions.deleteFeedback.mutate(f.id)}><Trash2 className="size-3.5" aria-hidden />{t('exercises.deleteTest')}</Button>}
                  <ReportButton targetType="feedback" targetId={f.id} />
                </div>
              </Card>
            </li>
          ))}
        </ul>
        {p.status === 'published' && !p.hidden && (
          <Card>
            <form onSubmit={onFeedback} className="space-y-3">
              <label htmlFor="feedback-body" className="block text-sm font-semibold">{t('projects.giveFeedback')}</label>
              <Textarea id="feedback-body" rows={3} maxLength={3000} value={feedback} onChange={(e) => setFeedback(e.target.value)} />
              {actions.addFeedback.isError && <Alert tone="error">{errorMessage(actions.addFeedback.error, t)}</Alert>}
              <Button type="submit" loading={actions.addFeedback.isPending} disabled={!feedback.trim()}>{t('moderation.send')}</Button>
            </form>
          </Card>
        )}
      </section>
    </div>
  )
}

type ProjectForm = { title: string; summary: string; description: string; repoUrl: string; demoUrl: string; tech: string }

export function ProjectEditorPage() {
  const { id } = useParams()
  const existing = useProject(id ?? '')
  if (id && existing.isPending) return <LoadingState />
  const p = id ? existing.data : undefined
  const initial: ProjectForm = { title: p?.title ?? '', summary: p?.summary ?? '', description: p?.description ?? '',
    repoUrl: p?.repoUrl ?? '', demoUrl: p?.demoUrl ?? '', tech: p?.tech.join(', ') ?? '' }
  return <ProjectEditor key={id ?? 'new'} id={id} initial={initial} />
}

function ProjectEditor({ id, initial }: { id?: string | undefined; initial: ProjectForm }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const save = useSaveProject()
  const [form, setForm] = useState(initial)
  const errors = save.error instanceof ApiError ? save.error.fieldErrors() : {}
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value })
  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate({ id, input: { ...form, tech: form.tech.split(',') } }, { onSuccess: (p) => navigate(`/projets/${p.id}`) })
  }
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader title={id ? t('projects.edit') : t('projects.new')} intro={t('projects.editorIntro')} />
      <Card>
        <form noValidate onSubmit={onSubmit} className="space-y-4">
          {save.isError && <Alert tone="error">{errorMessage(save.error, t)}</Alert>}
          <FormField label={t('exercises.title')} error={errors.title}><Input value={form.title} maxLength={120} onChange={set('title')} /></FormField>
          <FormField label={t('projects.summary')} hint={t('projects.summaryHint')} error={errors.summary}><Input value={form.summary} maxLength={300} onChange={set('summary')} /></FormField>
          <FormField label={t('projects.description')} error={errors.description}><Textarea rows={8} value={form.description} maxLength={10000} onChange={set('description')} /></FormField>
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField label={t('projects.repo')} hint="https://github.com/…" error={errors.repo_url}><Input type="url" value={form.repoUrl} onChange={set('repoUrl')} /></FormField>
            <FormField label={t('projects.demo')} hint="https://…" error={errors.demo_url}><Input type="url" value={form.demoUrl} onChange={set('demoUrl')} /></FormField>
          </div>
          <FormField label={t('projects.tech')} hint={t('projects.techHint')} error={errors.tech}><Input value={form.tech} onChange={set('tech')} /></FormField>
          <div className="flex gap-2">
            <Button type="submit" loading={save.isPending}>{t('common.save')}</Button>
            <Button type="button" variant="ghost" onClick={() => navigate(-1)}>{t('common.cancel')}</Button>
          </div>
        </form>
      </Card>
    </div>
  )
}
