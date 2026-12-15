import { zodResolver } from '@hookform/resolvers/zod'
import { ArrowLeft, Sparkles, X } from 'lucide-react'
import { useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { z } from 'zod'

import { errorMessage } from '@/shared/lib/error-message'
import { ApiError } from '@/shared/lib/http'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { useConfirm } from '@/shared/ui/use-confirm'
import { Card, CardTitle } from '@/shared/ui/card'
import { CodeEditor } from '@/shared/ui/code-editor'
import { FormField } from '@/shared/ui/form-field'
import { Input, Textarea } from '@/shared/ui/input'
import { ErrorState, LoadingState } from '@/shared/ui/states'

import { DIFFICULTIES, type GeneratedFiche, type ManagedExercise, type TestFile } from '../../domain/exercise'
import { useExerciseActions, useGenerateFiche, useManagedExercise, useSaveExercise } from '../hooks'

const schema = z.object({
  title: z.string().trim().min(3, 'validation.required').max(200),
  studentFilename: z.string().regex(/^[A-Za-z_][A-Za-z0-9_]*\.py$/, 'validation.required'),
  shortDescription: z.string().max(300),
  instructions: z.string(),
  difficulty: z.enum(DIFFICULTIES),
  maxAttempts: z.coerce.number().int().min(1).max(100),
  timeLimitMinutes: z.string(),
  starterCode: z.string(),
  solutionCode: z.string(),
  hints: z.string(),
})
type Values = z.infer<typeof schema>

const selectCls = 'min-h-11 w-full rounded-lg border border-border bg-surface px-3 text-sm'

function toValues(e?: ManagedExercise): Values {
  return {
    title: e?.title ?? '', studentFilename: e?.studentFilename ?? 'solution.py', shortDescription: e?.shortDescription ?? '',
    instructions: e?.instructions ?? '', difficulty: e?.difficulty ?? 'easy', maxAttempts: e?.maxAttempts ?? 3,
    timeLimitMinutes: e?.timeLimitMinutes ? String(e.timeLimitMinutes) : '', starterCode: e?.starterCode ?? '',
    solutionCode: e?.solutionCode ?? '', hints: (e?.hints ?? []).join('\n'),
  }
}

/** Aperçu de la fiche générée depuis un test, avec application en un clic aux champs de l'exercice. */
function FichePreview({ fiche, onApply, onIgnore }: { fiche: GeneratedFiche; onApply: () => void; onIgnore: () => void }) {
  const { t } = useTranslation()

  const renderInstructions = (text: string) => {
    const lines = text.split('\n').filter((l) => l.trim())
    const isNumbered = lines.every((l) => /^\d+\./.test(l.trim()))
    if (isNumbered) {
      return (
        <ol className="space-y-2 pl-6">
          {lines.map((line, i) => (
            <li key={i} className="text-sm leading-relaxed text-foreground">{line.trim().replace(/^\d+\.\s*/, '')}</li>
          ))}
        </ol>
      )
    }
    return (
      <div className="space-y-3">
        {lines.map((line, i) => (
          <p key={i} className="text-sm leading-relaxed text-foreground">{line}</p>
        ))}
      </div>
    )
  }

  return (
    <div className="space-y-5 rounded-lg border border-accent/40 bg-accent/5 p-5">
      <div className="flex items-center gap-2">
        <Sparkles className="size-4 text-accent" aria-hidden />
        <p className="font-bold text-sm">{t('exercises.ficheGenerated')}</p>
        <button type="button" onClick={onIgnore} aria-label={t('common.cancel')} className="ml-auto rounded p-1 text-muted-foreground hover:bg-surface-muted"><X className="size-4" aria-hidden /></button>
      </div>
      {fiche.needsReview && <Alert tone="warning">{t('exercises.ficheReview')}{fiche.reviewReasons.length > 0 && ` : ${fiche.reviewReasons.join(' · ')}`}</Alert>}

      <div className="space-y-1.5 border-l-2 border-accent/30 pl-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{t('exercises.title')}</p>
        <p className="text-base font-semibold text-foreground">{fiche.title}</p>
      </div>

      <div className="space-y-2 border-l-2 border-accent/30 pl-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{t('exercises.shortDescription')}</p>
        <p className="text-sm leading-relaxed text-foreground">{fiche.description}</p>
      </div>

      <div className="space-y-2 border-l-2 border-accent/30 pl-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{t('exercises.instructions')}</p>
        <div className="rounded bg-surface-muted/50 p-3">{renderInstructions(fiche.instructions)}</div>
      </div>

      <p className="text-xs text-muted-foreground pl-3">{t('exercises.ficheTargets', { count: fiche.testCount })}{fiche.targets.length > 0 && ` · ${fiche.targets.join(', ')}`}</p>

      <div className="flex gap-2 pt-2">
        <Button size="sm" onClick={onApply}><Sparkles className="size-4" aria-hidden />{t('exercises.ficheApply')}</Button>
        <Button size="sm" variant="ghost" onClick={onIgnore}>{t('exercises.ficheIgnore')}</Button>
      </div>
    </div>
  )
}

interface PublishControl { saved: boolean; onSaved: () => void; onPublish: () => void; publishing: boolean }

function ExerciseForm({ exercise, generated, onApplied, publish }: { exercise?: ManagedExercise; generated?: GeneratedFiche | null; onApplied?: () => void; publish?: PublishControl }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const save = useSaveExercise()
  const readOnly = exercise ? !exercise.canEdit : false
  const { register, handleSubmit, control, formState, setValue } = useForm<z.input<typeof schema>, unknown, Values>({ resolver: zodResolver(schema), defaultValues: toValues(exercise) })
  const err = (k?: string) => (k ? (k.startsWith('validation.') ? t(k) : k) : undefined)

  const applyFiche = () => {
    if (!generated) return
    const opts = { shouldDirty: true, shouldValidate: true }
    setValue('title', generated.title, opts)
    setValue('shortDescription', generated.description.slice(0, 300), opts)
    setValue('instructions', generated.instructions, opts)
    if (generated.starterCode.trim()) setValue('starterCode', generated.starterCode, opts)
    if (generated.studentFilename) setValue('studentFilename', generated.studentFilename, opts)
    onApplied?.()
  }

  const onSubmit = handleSubmit((v) => {
    const input = {
      title: v.title, studentFilename: v.studentFilename, shortDescription: v.shortDescription, instructions: v.instructions,
      difficulty: v.difficulty, maxAttempts: v.maxAttempts, timeLimitMinutes: v.timeLimitMinutes ? Number(v.timeLimitMinutes) : null,
      starterCode: v.starterCode, solutionCode: v.solutionCode, hints: v.hints.split('\n').map((h) => h.trim()).filter(Boolean),
    }
    save.mutate({ ...(exercise && { id: exercise.id, version: exercise.version }), input }, {
      onSuccess: (saved) => (exercise ? publish?.onSaved() : navigate(`/gestion/exercices/${saved.id}`, { replace: true })),
    })
  })

  return (
    <form noValidate onSubmit={onSubmit} className="space-y-4">
      {generated && !readOnly && <FichePreview fiche={generated} onApply={applyFiche} onIgnore={() => onApplied?.()} />}
      {save.isSuccess && !exercise && <Alert tone="success">{t('exercises.exerciseSaved')}</Alert>}
      {save.isError && <Alert tone="error">{errorMessage(save.error, t)}</Alert>}
      <fieldset disabled={readOnly} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField label={t('exercises.title')} error={err(formState.errors.title?.message)}><Input {...register('title')} /></FormField>
          <FormField label={t('exercises.studentFilename')} hint={t('exercises.studentFilenameHint')} error={err(formState.errors.studentFilename?.message)}>
            <Input {...register('studentFilename')} className="font-mono" />
          </FormField>
        </div>
        <FormField label={t('exercises.shortDescription')}><Input {...register('shortDescription')} /></FormField>
        <FormField label={t('exercises.instructions')}><Textarea rows={6} {...register('instructions')} /></FormField>
        <div className="grid gap-4 sm:grid-cols-3">
          <FormField label={t('exercises.level')}>
            <select className={selectCls} {...register('difficulty')}>
              {DIFFICULTIES.map((d) => <option key={d} value={d}>{t(`exercises.difficulty.${d}`)}</option>)}
            </select>
          </FormField>
          <FormField label={t('exercises.maxAttempts')}><Input type="number" min={1} max={100} {...register('maxAttempts')} /></FormField>
          <FormField label={t('exercises.timeLimitMinutes')}><Input type="number" min={1} max={600} {...register('timeLimitMinutes')} /></FormField>
        </div>
        <FormField label={t('exercises.hintsLabel')}><Textarea rows={3} {...register('hints')} /></FormField>
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="space-y-1.5">
            <p className="text-sm font-semibold">{t('exercises.starterCode')}</p>
            <Controller control={control} name="starterCode" render={({ field }) => <CodeEditor label={t('exercises.starterCode')} value={field.value} onChange={field.onChange} readOnly={readOnly} height="260px" />} />
          </div>
          {!readOnly && (
            <div className="space-y-1.5">
              <p className="text-sm font-semibold">{t('exercises.solutionCode')}</p>
              <Controller control={control} name="solutionCode" render={({ field }) => <CodeEditor label={t('exercises.solutionCode')} value={field.value} onChange={field.onChange} height="260px" />} />
            </div>
          )}
        </div>
      </fieldset>
      {/* Le retour d'enregistrement vit dans Management : ce formulaire est recréé à chaque nouvelle version. */}
      {exercise && publish?.saved && (
        <Alert tone="success">{exercise.status === 'published' ? t('exercises.savedLive') : t('exercises.savedNotPublished')}</Alert>
      )}
      {!readOnly && (
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <Button type="submit" loading={save.isPending}>{exercise ? t('exercises.saveExercise') : t('exercises.createExercise')}</Button>
            {exercise && publish && exercise.status !== 'published' && (
              <Button type="button" variant="accent" loading={publish.publishing} onClick={publish.onPublish}>{t('exercises.publish')}</Button>
            )}
          </div>
          {exercise?.status === 'published' && <p className="text-sm text-muted-foreground">{t('exercises.liveHint')}</p>}
        </div>
      )}
    </form>
  )
}

function TestEditor({ exerciseId, test, onDone, onGenerated }: { exerciseId: string; test?: TestFile; onDone?: () => void; onGenerated?: (f: GeneratedFiche) => void }) {
  const { t } = useTranslation()
  const actions = useExerciseActions(exerciseId)
  const generate = useGenerateFiche()
  const [name, setName] = useState(test?.name ?? '')
  const [content, setContent] = useState(test?.content ?? 'from solution import *\n\n\ndef test_exemple():\n    assert True\n')
  const [visibility, setVisibility] = useState(test?.visibility ?? 'public')
  const [weight, setWeight] = useState(test?.weight ?? 1)
  const [message, setMessage] = useState(test?.teacherMessage ?? '')
  const mutation = test ? actions.updateTest : actions.addTest
  // Génère la fiche (titre, description, consignes, code de départ) déduite de ce test.
  const runGenerate = () => onGenerated && content.trim() &&
    generate.mutate({ content, hidden: visibility === 'hidden' }, { onSuccess: (f) => onGenerated(f) })
  const save = () => {
    const input = { name, content, visibility, weight, teacherMessage: message }
    if (test) actions.updateTest.mutate({ testId: test.id, input }, { onSuccess: () => onDone?.() })
    // Une fois le test inséré, la fiche est générée automatiquement et proposée à l'enseignant.
    else actions.addTest.mutate(input, { onSuccess: () => { setName(''); onDone?.(); runGenerate() } })
  }
  return (
    <div className="space-y-3 rounded-lg border border-border p-4">
      {mutation.isError && <Alert tone="error">{errorMessage(mutation.error, t)}</Alert>}
      <div className="grid gap-3 sm:grid-cols-[2fr_1fr_1fr]">
        <FormField label={t('exercises.testName')}><Input value={name} onChange={(e) => setName(e.target.value)} /></FormField>
        <FormField label={t('exercises.visibility')}>
          <select className={selectCls} value={visibility} onChange={(e) => setVisibility(e.target.value as 'public' | 'hidden')}>
            <option value="public">{t('exercises.public')}</option>
            <option value="hidden">{t('exercises.hidden')}</option>
          </select>
        </FormField>
        <FormField label={t('exercises.weight')}><Input type="number" min={1} max={100} value={weight} onChange={(e) => setWeight(Number(e.target.value))} /></FormField>
      </div>
      <CodeEditor label={t('exercises.testContent')} value={content} onChange={setContent} height="220px" />
      <FormField label={t('exercises.teacherMessage')}><Input value={message} onChange={(e) => setMessage(e.target.value)} /></FormField>
      <div className="flex flex-wrap gap-2">
        <Button onClick={save} loading={mutation.isPending} disabled={!name.trim() || !content.trim()}>{test ? t('exercises.saveTest') : t('exercises.addTest')}</Button>
        {onGenerated && <Button variant="outline" onClick={runGenerate} loading={generate.isPending} disabled={!content.trim()}><Sparkles className="size-4" aria-hidden />{t('exercises.ficheFromTest')}</Button>}
        {test && <Button variant="danger" onClick={() => actions.removeTest.mutate(test.id)} loading={actions.removeTest.isPending}>{t('exercises.deleteTest')}</Button>}
      </div>
      {generate.isError && <Alert tone="error">{errorMessage(generate.error, t)}</Alert>}
      {actions.removeTest.isError && <Alert tone="error">{errorMessage(actions.removeTest.error, t)}</Alert>}
    </div>
  )
}

function Management({ exercise, tests }: { exercise: ManagedExercise; tests: TestFile[] }) {
  const { t } = useTranslation()
  const confirm = useConfirm()
  const navigate = useNavigate()
  const actions = useExerciseActions(exercise.id)
  const [fiche, setFiche] = useState<GeneratedFiche | null>(null)
  const [saved, setSaved] = useState(false)
  const busy = actions.setStatus.isPending || actions.setActive.isPending
  const anyError = [actions.setStatus, actions.setActive, actions.remove, actions.verify].find((m) => m.isError)?.error
  return (
    <div className="space-y-6">
      {!exercise.canEdit && <Alert tone="info">{t('exercises.readOnly')}</Alert>}
      {exercise.canEdit && (
        <Card className="flex flex-wrap items-center gap-2">
          <span className="mr-2 text-sm font-semibold">{t(`exercises.status.${exercise.status}`)}{!exercise.isActive && ` · ${t('exercises.inactive')}`}</span>
          {exercise.status !== 'published' && <Button size="sm" variant="accent" disabled={busy} onClick={() => actions.setStatus.mutate('published')}>{t('exercises.publish')}</Button>}
          {exercise.status === 'published' && <Button size="sm" variant="outline" disabled={busy} onClick={() => actions.setStatus.mutate('draft')}>{t('exercises.unpublish')}</Button>}
          {exercise.status !== 'archived' && <Button size="sm" variant="outline" disabled={busy} onClick={() => actions.setStatus.mutate('archived')}>{t('exercises.archive')}</Button>}
          <Button size="sm" variant="outline" disabled={busy} onClick={() => actions.setActive.mutate(!exercise.isActive)}>{exercise.isActive ? t('exercises.deactivate') : t('exercises.activate')}</Button>
          <Button size="sm" variant="outline" loading={actions.verify.isPending} onClick={() => actions.verify.mutate()}>{t('exercises.verify')}</Button>
          <Button asChild size="sm" variant="ghost"><Link to={`/gestion/exercices/${exercise.id}/soumissions`}>{t('exercises.submissions')}</Link></Button>
          <Button asChild size="sm" variant="ghost"><Link to={`/gestion/exercices/${exercise.id}/direct`}>{t('live.short')}</Link></Button>
          <Button size="sm" variant="danger" className="ml-auto" loading={actions.remove.isPending}
            onClick={() => void confirm(t('exercises.deleteConfirm')).then((ok) => ok && actions.remove.mutate(undefined, { onSuccess: () => navigate('/gestion/exercices') }))}>
            {t('exercises.deleteExercise')}
          </Button>
        </Card>
      )}
      {anyError && <Alert tone={anyError instanceof ApiError && anyError.status === 503 ? 'info' : 'error'}>{errorMessage(anyError, t)}</Alert>}
      {actions.verify.data && <Alert tone={actions.verify.data.score === 100 ? 'success' : 'error'}>{t('exercises.verifyResult', { score: actions.verify.data.score })}</Alert>}
      <Card className="space-y-4"><ExerciseForm key={exercise.version} exercise={exercise} generated={fiche} onApplied={() => setFiche(null)}
        publish={{ saved, onSaved: () => setSaved(true), publishing: actions.setStatus.isPending,
          onPublish: () => actions.setStatus.mutate('published', { onSuccess: () => setSaved(false) }) }} /></Card>
      <Card className="space-y-4">
        <CardTitle>{t('exercises.tests')}</CardTitle>
        <p className="text-sm text-muted-foreground">{t('exercises.ficheHint')}</p>
        {tests.length === 0 && <Alert tone="info">{t('exercises.noTests')}</Alert>}
        {tests.map((test) => exercise.canEdit ? <TestEditor key={test.id} exerciseId={exercise.id} test={test} onGenerated={setFiche} /> : (
          <p key={test.id} className="text-sm">{test.name} — {test.visibility === 'hidden' ? t('exercises.hidden') : t('exercises.public')} · {t('exercises.weight')} {test.weight}</p>
        ))}
        {exercise.canEdit && (<><h3 className="pt-2 text-sm font-bold">{t('exercises.addTest')}</h3><TestEditor exerciseId={exercise.id} onGenerated={setFiche} /></>)}
      </Card>
    </div>
  )
}

export function ExerciseEditorPage() {
  const { t } = useTranslation()
  const { id } = useParams()
  const data = useManagedExercise(id)
  return (
    <div className="space-y-4">
      <Link to="/gestion/exercices" className="inline-flex items-center gap-1 text-sm font-semibold text-accent"><ArrowLeft className="size-4" aria-hidden /> {t('exercises.manageTitle')}</Link>
      <h1 className="text-2xl font-extrabold">{id ? (data.data?.exercise.title ?? '') : t('exercises.newExercise')}</h1>
      {!id ? <Card><ExerciseForm /></Card> : data.isPending ? <LoadingState /> : data.isError ? <ErrorState message={errorMessage(data.error, t)} /> : (
        <Management exercise={data.data.exercise} tests={data.data.tests} />
      )}
    </div>
  )
}
