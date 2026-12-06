import { FileUp, FolderUp, Sparkles, Wand2 } from 'lucide-react'
import { useState, type ChangeEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'

import { useDependencies } from '@/app/dependencies'
import { DifficultyBadge } from '@/features/exercises/presentation/components'
import { folderPath } from '@/features/learning/domain/learning'
import { useTree } from '@/features/learning/presentation/hooks'
import { errorMessage } from '@/shared/lib/error-message'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { Card, CardTitle } from '@/shared/ui/card'
import { Input, Textarea } from '@/shared/ui/input'
import { Badge, PageHeader, selectClass } from '@/shared/ui/page-header'

import type { ImportSource } from '../../application/ports'
import { keepForImport, type Generated, type ImportChoice } from '../../domain/admin'
import { useGenerate, useImport } from '../hooks'

const MAX_ZIP = 8 * 1024 * 1024

function readAsDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result))
    reader.onerror = () => reject(reader.error ?? new Error('read'))
    reader.readAsDataURL(file)
  })
}

function GeneratePanel() {
  const { t } = useTranslation()
  const generate = useGenerate()
  const { exercises } = useDependencies()
  const navigate = useNavigate()
  const [content, setContent] = useState('')
  const [hidden, setHidden] = useState(false)
  const [creating, setCreating] = useState<string | null>(null)
  const create = async (g: Generated) => {
    setCreating(null)
    try {
      const ex = await exercises.create({ title: g.title, studentFilename: g.studentFilename, shortDescription: g.description,
        instructions: g.instructions, starterCode: g.starterCode })
      await exercises.addTest(ex.id, { name: hidden ? 'Tests cachés' : 'Tests', content, visibility: hidden ? 'hidden' : 'public' })
      navigate(`/gestion/exercices/${ex.id}`)
    } catch (e) {
      setCreating(errorMessage(e, t))
    }
  }
  return (
    <Card className="space-y-4">
      <CardTitle className="flex items-center gap-2"><Wand2 className="size-5 text-accent" aria-hidden />{t('admin.import.generateTitle')}</CardTitle>
      <p className="text-sm text-muted-foreground">{t('admin.import.generateIntro')}</p>
      <Textarea aria-label={t('exercises.testContent')} rows={8} className="font-mono" value={content} onChange={(e) => setContent(e.target.value)} placeholder={'from calculatrice import addition\n\ndef test_addition():\n    assert addition(2, 3) == 5'} />
      <label className="inline-flex items-center gap-2 text-sm"><input type="checkbox" className="size-4" checked={hidden} onChange={(e) => setHidden(e.target.checked)} />{t('admin.import.hiddenTest')}</label>
      <Button onClick={() => generate.mutate({ content, path: 'test_exercice.py', hidden })} loading={generate.isPending} disabled={!content.trim()}>
        <Sparkles className="size-4" aria-hidden />{t('admin.import.generate')}
      </Button>
      {generate.isError && <Alert tone="error">{errorMessage(generate.error, t)}</Alert>}
      {generate.data && (
        <div className="space-y-3 rounded-lg border border-border p-4">
          {generate.data.needsReview && <Alert>{t('admin.import.review')} {generate.data.reviewReasons.join(' ')}</Alert>}
          <p className="font-bold">{generate.data.title}</p>
          <p className="text-sm">{generate.data.description}</p>
          <pre className="whitespace-pre-wrap text-sm">{generate.data.instructions}</pre>
          <pre className="overflow-auto rounded bg-surface-muted p-3 font-mono text-xs">{generate.data.starterCode}</pre>
          {creating && <Alert tone="error">{creating}</Alert>}
          <Button variant="accent" onClick={() => void create(generate.data)}>{t('admin.import.createFromGenerated')}</Button>
        </div>
      )}
    </Card>
  )
}

export function ImportPage() {
  const { t } = useTranslation()
  const { preview, apply } = useImport()
  const tree = useTree()
  const [source, setSource] = useState<ImportSource | null>(null)
  const [choices, setChoices] = useState<Record<string, ImportChoice>>({})
  const [parent, setParent] = useState('')
  const [publish, setPublish] = useState(false)
  const [readError, setReadError] = useState<string | null>(null)

  const load = (next: ImportSource) => {
    setSource(next)
    apply.reset()
    preview.mutate(next, {
      onSuccess: (p) => setChoices(Object.fromEntries(p.exercises.map((e) => [e.key, { include: true, title: e.title, difficulty: e.difficulty, maxAttempts: e.maxAttempts }]))),
    })
  }
  const onFolder = async (e: ChangeEvent<HTMLInputElement>) => {
    setReadError(null)
    const files = Array.from(e.target.files ?? []).filter((f) => keepForImport(f.webkitRelativePath || f.name, f.size))
    if (!files.length) return setReadError(t('admin.import.noFiles'))
    load({ files: await Promise.all(files.map(async (f) => ({ path: f.webkitRelativePath || f.name, content: await f.text() }))) })
  }
  const onZip = async (e: ChangeEvent<HTMLInputElement>) => {
    setReadError(null)
    const file = e.target.files?.[0]
    if (!file) return
    if (file.size > MAX_ZIP) return setReadError(t('admin.import.zipTooBig'))
    load({ files: [], zipBase64: await readAsDataUrl(file) })
  }
  const setChoice = (key: string, patch: Partial<ImportChoice>) => setChoices((c) => ({ ...c, [key]: { ...c[key]!, ...patch } }))
  const folders = tree.data?.folders ?? []
  const selected = Object.values(choices).filter((c) => c.include).length

  return (
    <div className="space-y-6">
      <PageHeader title={t('admin.import.title')} intro={t('admin.import.intro')} />
      <Card className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="flex cursor-pointer flex-col items-center gap-2 rounded-2xl border-2 border-dashed border-border p-6 text-center hover:border-accent">
            <FolderUp className="size-8 text-accent" aria-hidden />
            <span className="font-semibold">{t('admin.import.chooseFolder')}</span>
            <span className="text-xs text-muted-foreground">{t('admin.import.folderHelp')}</span>
            <input type="file" className="sr-only" multiple onChange={(e) => void onFolder(e)} {...{ webkitdirectory: '', directory: '' }} />
          </label>
          <label className="flex cursor-pointer flex-col items-center gap-2 rounded-2xl border-2 border-dashed border-border p-6 text-center hover:border-accent">
            <FileUp className="size-8 text-accent" aria-hidden />
            <span className="font-semibold">{t('admin.import.chooseZip')}</span>
            <span className="text-xs text-muted-foreground">{t('admin.import.zipHelp')}</span>
            <input type="file" accept=".zip,application/zip" className="sr-only" onChange={(e) => void onZip(e)} />
          </label>
        </div>
        <p className="text-xs text-muted-foreground">{t('admin.import.structure')}</p>
        {readError && <Alert tone="error">{readError}</Alert>}
        {preview.isPending && <p role="status" className="text-sm">{t('admin.import.analyzing')}</p>}
        {preview.isError && <Alert tone="error">{errorMessage(preview.error, t)}</Alert>}
      </Card>

      {preview.data && source && !apply.data && (
        <Card className="space-y-4">
          <CardTitle>{t('admin.import.previewTitle', { count: preview.data.exercises.length, files: preview.data.filesRead })}</CardTitle>
          {preview.data.warnings.map((w) => <Alert key={w}>{w}</Alert>)}
          <ul className="divide-y divide-border">
            {preview.data.exercises.map((e) => {
              const c = choices[e.key]
              if (!c) return null
              return (
                <li key={e.key} className="space-y-2 py-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <input type="checkbox" className="size-4" aria-label={t('admin.import.include', { title: c.title })} checked={c.include} onChange={(ev) => setChoice(e.key, { include: ev.target.checked })} />
                    <span className="text-xs text-muted-foreground">{e.folderPath.join(' › ') || '—'}</span>
                    <code className="text-xs">{e.studentFilename}</code>
                    <DifficultyBadge value={c.difficulty} />
                    {e.generated && <Badge tone="accent"><Sparkles className="size-3.5" aria-hidden />{t('admin.import.generatedBadge')}</Badge>}
                    {e.hasSolution && <Badge tone="success">{t('admin.import.solutionFound')}</Badge>}
                    <span className="text-xs text-muted-foreground">{t('admin.import.testsCount', { count: e.tests.length, hidden: e.tests.filter((x) => x.visibility === 'hidden').length })}</span>
                  </div>
                  {c.include && (
                    <div className="grid gap-2 sm:grid-cols-[1fr_10rem_8rem]">
                      <Input aria-label={t('exercises.title')} value={c.title} maxLength={200} onChange={(ev) => setChoice(e.key, { title: ev.target.value })} />
                      <select aria-label={t('exercises.level')} className={selectClass} value={c.difficulty} onChange={(ev) => setChoice(e.key, { difficulty: ev.target.value as ImportChoice['difficulty'] })}>
                        {(['easy', 'medium', 'hard'] as const).map((d) => <option key={d} value={d}>{t(`exercises.difficulty.${d}`)}</option>)}
                      </select>
                      <Input type="number" min={1} max={100} aria-label={t('exercises.maxAttempts')} value={c.maxAttempts} onChange={(ev) => setChoice(e.key, { maxAttempts: Number(ev.target.value) || 1 })} />
                    </div>
                  )}
                  {e.warnings.length > 0 && <ul className="list-inside list-disc text-xs text-muted-foreground">{e.warnings.map((w) => <li key={w}>{w}</li>)}</ul>}
                </li>
              )
            })}
          </ul>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="space-y-1 text-sm">
              <span className="block font-semibold">{t('admin.import.destination')}</span>
              <select className={`${selectClass} w-full`} value={parent} onChange={(e) => setParent(e.target.value)}>
                <option value="">{t('learning.atRoot')}</option>
                {folders.map((f) => <option key={f.id} value={f.id}>{folderPath(folders, f.id)}</option>)}
              </select>
            </label>
            <label className="flex items-start gap-2 text-sm sm:pt-6">
              <input type="checkbox" className="mt-0.5 size-4" checked={publish} onChange={(e) => setPublish(e.target.checked)} />
              <span>{t('admin.import.publish')}<span className="block text-xs text-muted-foreground">{t('admin.import.publishHelp')}</span></span>
            </label>
          </div>
          {apply.isError && <Alert tone="error">{errorMessage(apply.error, t)}</Alert>}
          <Button variant="accent" disabled={!selected} loading={apply.isPending} onClick={() => apply.mutate({ source, choices, parentFolderId: parent || null, publish })}>
            {t('admin.import.create', { count: selected })}
          </Button>
        </Card>
      )}

      {apply.data && (
        <Card className="space-y-3">
          <Alert tone="success">{t('admin.import.done', { count: apply.data.length })}</Alert>
          <ul className="divide-y divide-border text-sm">
            {apply.data.map((r) => (
              <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <Link className="font-semibold text-accent" to={`/gestion/exercices/${r.id}`}>{r.title}</Link>
                <span className="text-muted-foreground">{t(`exercises.status.${r.status}`)}{r.message && ` · ${r.message}`}</span>
              </li>
            ))}
          </ul>
          <Button variant="outline" onClick={() => { apply.reset(); preview.reset(); setSource(null) }}>{t('admin.import.again')}</Button>
        </Card>
      )}

      <GeneratePanel />
    </div>
  )
}
