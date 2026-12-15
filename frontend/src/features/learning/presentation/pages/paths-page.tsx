import { ChevronRight, FolderOpen, FolderPlus, Pencil, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { hasRole } from '@/features/identity/domain/user'
import { useCurrentUser } from '@/features/identity/presentation/hooks'
import { DifficultyBadge, ScoreBadge } from '@/features/exercises/presentation/components'
import { errorMessage } from '@/shared/lib/error-message'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { useConfirm } from '@/shared/ui/use-confirm'
import { Card } from '@/shared/ui/card'
import { Input } from '@/shared/ui/input'
import { PageHeader, ProgressBar, selectClass } from '@/shared/ui/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'

import { buildTree, folderPath, type ExerciseProgress, type Folder, type TreeNode } from '../../domain/learning'
import { StateBadge } from '../components'
import { useFolderActions, useTree } from '../hooks'

function ExerciseRow({ e, staff, folders }: { e: ExerciseProgress; staff: boolean; folders: Folder[] }) {
  const { t } = useTranslation()
  const { place } = useFolderActions()
  return (
    <li className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex min-w-0 items-center gap-3">
        {!staff && <StateBadge state={e.state} />}
        <Link to={staff ? `/gestion/exercices/${e.exerciseId}` : `/exercices/${e.exerciseId}`} className="truncate font-semibold hover:text-accent">
          {e.title}
        </Link>
        <DifficultyBadge value={e.difficulty} />
        {staff && e.status !== 'published' && <span className="text-xs text-muted-foreground">{t(`exercises.status.${e.status}`)}</span>}
      </div>
      {staff ? (
        <select
          aria-label={t('learning.moveExercise', { title: e.title })}
          className={`${selectClass} max-w-64`}
          value={e.folderId ?? ''}
          onChange={(ev) => place.mutate({ exerciseId: e.exerciseId, folderId: ev.target.value || null })}
        >
          <option value="">{t('learning.noFolder')}</option>
          {folders.map((f) => <option key={f.id} value={f.id}>{folderPath(folders, f.id)}</option>)}
        </select>
      ) : (
        <ScoreBadge score={e.bestScore} />
      )}
      {place.isError && <Alert tone="error">{errorMessage(place.error, t)}</Alert>}
    </li>
  )
}

function FolderSection({ node, staff, folders, depth }: { node: TreeNode; staff: boolean; folders: Folder[]; depth: number }) {
  const { t } = useTranslation()
  const confirm = useConfirm()
  const { rename, remove } = useFolderActions()
  const { folder } = node
  const percent = folder.total ? (100 * folder.done) / folder.total : 0
  const onRename = () => {
    const name = window.prompt(t('learning.renamePrompt'), folder.name)
    if (name && name.trim() && name !== folder.name) rename.mutate({ id: folder.id, name })
  }
  const onDelete = () => {
    void confirm(t('learning.deleteConfirm', { name: folder.name })).then((ok) => ok && remove.mutate(folder.id))
  }
  return (
    <details open={depth === 0} className="group rounded-card border border-border bg-surface">
      <summary className="flex cursor-pointer list-none items-center gap-3 p-4">
        <ChevronRight className="size-4 shrink-0 transition-transform group-open:rotate-90" aria-hidden />
        <FolderOpen className="size-5 shrink-0 text-accent" aria-hidden />
        <span className="flex-1 font-bold">{folder.name}</span>
        {!staff && folder.total > 0 && (
          <span className="hidden w-40 items-center gap-2 text-xs text-muted-foreground sm:flex">
            <ProgressBar value={percent} label={t('learning.folderProgress', { name: folder.name })} />
            {folder.done}/{folder.total}
          </span>
        )}
        {staff && <span className="text-xs text-muted-foreground">{t('learning.exerciseCount', { count: folder.total })}</span>}
        {staff && folder.canEdit && (
          <span className="flex gap-1">
            <Button variant="ghost" size="icon" aria-label={t('learning.rename', { name: folder.name })} onClick={(e) => { e.preventDefault(); onRename() }}>
              <Pencil className="size-4" aria-hidden />
            </Button>
            <Button variant="ghost" size="icon" aria-label={t('learning.delete', { name: folder.name })} onClick={(e) => { e.preventDefault(); onDelete() }}>
              <Trash2 className="size-4" aria-hidden />
            </Button>
          </span>
        )}
      </summary>
      <div className="space-y-3 border-t border-border px-4 pb-4">
        {(rename.isError || remove.isError) && <Alert tone="error">{errorMessage(rename.error ?? remove.error, t)}</Alert>}
        {node.exercises.length > 0 && (
          <ul className="divide-y divide-border">
            {node.exercises.map((e) => <ExerciseRow key={e.exerciseId} e={e} staff={staff} folders={folders} />)}
          </ul>
        )}
        {node.children.map((c) => <FolderSection key={c.folder.id} node={c} staff={staff} folders={folders} depth={depth + 1} />)}
        {!node.exercises.length && !node.children.length && <p className="pt-3 text-sm text-muted-foreground">{t('learning.emptyFolder')}</p>}
      </div>
    </details>
  )
}

function NewFolderForm({ folders }: { folders: Folder[] }) {
  const { t } = useTranslation()
  const { create } = useFolderActions()
  const [name, setName] = useState('')
  const [parent, setParent] = useState('')
  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    if (!name.trim()) return
    create.mutate({ name, parentId: parent || null }, { onSuccess: () => setName('') })
  }
  return (
    <Card className="space-y-3">
      <form onSubmit={onSubmit} className="flex flex-col gap-2 sm:flex-row">
        <Input aria-label={t('learning.folderName')} placeholder={t('learning.folderName')} value={name} maxLength={100} onChange={(e) => setName(e.target.value)} />
        <select aria-label={t('learning.parentFolder')} className={selectClass} value={parent} onChange={(e) => setParent(e.target.value)}>
          <option value="">{t('learning.atRoot')}</option>
          {folders.map((f) => <option key={f.id} value={f.id}>{folderPath(folders, f.id)}</option>)}
        </select>
        <Button type="submit" loading={create.isPending}><FolderPlus className="size-4" aria-hidden />{t('learning.newFolder')}</Button>
      </form>
      {create.isError && <Alert tone="error">{errorMessage(create.error, t)}</Alert>}
    </Card>
  )
}

export function PathsPage() {
  const { t } = useTranslation()
  const { data: user } = useCurrentUser()
  const tree = useTree()
  const staff = hasRole(user, 'mentor', 'admin')
  if (tree.isPending) return <LoadingState />
  if (tree.isError) return <ErrorState message={errorMessage(tree.error, t)} onRetry={() => void tree.refetch()} />
  const { roots, loose } = buildTree(tree.data)
  const folders = [...tree.data.folders].sort((a, b) => folderPath(tree.data.folders, a.id).localeCompare(folderPath(tree.data.folders, b.id)))
  return (
    <div className="space-y-6">
      <PageHeader
        title={t('learning.title')}
        intro={staff ? t('learning.staffIntro') : t('learning.intro')}
        actions={staff ? <Button asChild variant="outline"><Link to="/gestion/import">{t('admin.import.title')}</Link></Button> : undefined}
      />
      {staff && <NewFolderForm folders={folders} />}
      {roots.length === 0 && loose.length === 0 ? (
        <EmptyState title={t('learning.empty')} />
      ) : (
        <div className="space-y-4">
          {roots.map((n) => <FolderSection key={n.folder.id} node={n} staff={staff} folders={folders} depth={0} />)}
          {loose.length > 0 && (
            <Card>
              <h2 className="font-bold">{t('learning.otherExercises')}</h2>
              <ul className="divide-y divide-border">
                {loose.map((e) => <ExerciseRow key={e.exerciseId} e={e} staff={staff} folders={folders} />)}
              </ul>
            </Card>
          )}
        </div>
      )}
    </div>
  )
}
