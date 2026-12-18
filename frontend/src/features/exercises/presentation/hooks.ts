import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'

import { useDependencies } from '@/app/dependencies-context'

import type { ExerciseInput, TestFileInput } from '../application/ports'
import type { ExerciseStatus, Workspace } from '../domain/exercise'

export const exerciseKeys = {
  catalog: (search: string) => ['exercises', 'catalog', search] as const,
  workspace: (id: string) => ['exercises', 'workspace', id] as const,
  submission: (id: string) => ['exercises', 'submission', id] as const,
  managed: (mine: boolean) => ['exercises', 'managed', mine] as const,
  managedOne: (id: string) => ['exercises', 'managed', 'one', id] as const,
  submissions: (id: string) => ['exercises', 'submissions', id] as const,
}

export function useCatalog(search: string) {
  const { exercises } = useDependencies()
  return useQuery({ queryKey: exerciseKeys.catalog(search), queryFn: () => exercises.catalog(search || undefined) })
}

export function useWorkspace(id: string) {
  const { exercises } = useDependencies()
  // jamais mis en cache longtemps : le code change en continu
  return useQuery({ queryKey: exerciseKeys.workspace(id), queryFn: () => exercises.workspace(id), staleTime: 0, gcTime: 0 })
}

export function useSubmission(id: string) {
  const { exercises } = useDependencies()
  return useQuery({ queryKey: exerciseKeys.submission(id), queryFn: () => exercises.submission(id) })
}

/** Sauvegarde automatique du brouillon, 1,5 s après la dernière frappe. */
export function useAutosave(exerciseId: string, code: string, enabled: boolean) {
  const { exercises } = useDependencies()
  const [state, setState] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle')
  const last = useRef(code)
  useEffect(() => {
    if (!enabled || code === last.current) return
    const timer = setTimeout(() => {
      setState('saving')
      exercises
        .saveDraft(exerciseId, code)
        .then(() => {
          last.current = code
          setState('saved')
        })
        .catch(() => setState('error'))
    }, 1500)
    return () => clearTimeout(timer)
  }, [code, enabled, exerciseId, exercises])
  return state
}

/** Temps passé, onglet visible (suivi du mentor) : 30 s envoyées quand l'onglet est visible. La limite de temps, elle,
 * se compte sur l'horloge du serveur depuis l'ouverture ; la réponse signale le verrouillage à son terme. */
export function useTimeTracking(w: Workspace | undefined, onLocked: () => void) {
  const { exercises } = useDependencies()
  const [seconds, setSeconds] = useState(0)
  const base = w?.timeSpentSeconds ?? 0
  const active = !!w && !w.locked
  const exerciseId = w?.exercise.id
  useEffect(() => {
    if (!active || !exerciseId) return
    let local = 0
    const tick = setInterval(() => {
      if (document.visibilityState === 'visible') setSeconds((s) => s + 1)
      local += document.visibilityState === 'visible' ? 1 : 0
    }, 1000)
    const report = setInterval(() => {
      if (local <= 0) return
      const sent = Math.min(local, 120)
      local -= sent
      exercises
        .trackTime(exerciseId, sent)
        .then((state) => state.locked && onLocked())
        .catch(() => undefined)
    }, 30_000)
    return () => {
      clearInterval(tick)
      clearInterval(report)
    }
  }, [active, exerciseId, exercises, onLocked])
  return base + seconds
}

export function useRun() {
  const { exercises } = useDependencies()
  return useMutation({ meta: { toast: false }, mutationFn: ({ w, code }: { w: Workspace; code: string }) => exercises.runLocally(w, code) })
}

export function useSubmit(exerciseId: string) {
  const { exercises } = useDependencies()
  const qc = useQueryClient()
  return useMutation({
    meta: { toast: false }, mutationFn: ({ code, final }: { code: string; final: boolean }) => exercises.submit(exerciseId, code, final),
    onSuccess: (r) => {
      // mise à jour immédiate depuis la réponse (tentatives, meilleur score, historique, verrou)
      qc.setQueryData<Workspace>(exerciseKeys.workspace(exerciseId), (old) => old && {
        ...old, attemptsUsed: r.attemptsUsed, attemptsAllowed: r.attemptsAllowed, locked: r.locked || old.locked,
        bestScore: Math.max(old.bestScore ?? 0, r.submission.score), submissions: [r.submission, ...old.submissions],
      })
      void qc.invalidateQueries({ queryKey: ['exercises', 'catalog'] })
    },
    // Temps écoulé (horloge du serveur) : le dernier brouillon a été soumis et le travail verrouillé.
    onError: () => void qc.invalidateQueries({ queryKey: exerciseKeys.workspace(exerciseId) }),
  })
}

// ------------------------------------------------------------------ gestion
export function useManagedList(mine: boolean) {
  const { exercises } = useDependencies()
  return useQuery({ queryKey: exerciseKeys.managed(mine), queryFn: () => exercises.listManaged(mine) })
}

export function useRemoveAllExercises() {
  const { exercises } = useDependencies()
  const qc = useQueryClient()
  return useMutation({
    meta: { toast: 'toast.deleted' }, mutationFn: () => exercises.removeAll(),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['exercises'] })
    },
  })
}

export function useManagedExercise(id: string | undefined) {
  const { exercises } = useDependencies()
  return useQuery({ queryKey: exerciseKeys.managedOne(id ?? ''), queryFn: () => exercises.getManaged(id!), enabled: !!id })
}

function useInvalidateManaged() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ queryKey: ['exercises'] })
}

export function useSaveExercise() {
  const { exercises } = useDependencies()
  const invalidate = useInvalidateManaged()
  return useMutation({
    meta: { toast: 'toast.saved' }, mutationFn: ({ id, version, input }: { id?: string; version?: number; input: ExerciseInput }) =>
      id && version ? exercises.update(id, version, input) : exercises.create(input),
    onSuccess: invalidate,
  })
}

/** Génère une fiche structurée (titre, description, consignes, code de départ) à partir d'un test. */
export function useGenerateFiche() {
  const { exercises } = useDependencies()
  return useMutation({ mutationFn: (v: { content: string; path?: string; hidden: boolean }) => exercises.generateFiche(v.content, v.path ?? 'test_exercice.py', v.hidden) })
}

export function useExerciseActions(id: string) {
  const { exercises } = useDependencies()
  const invalidate = useInvalidateManaged()
  const opts = { onSuccess: invalidate }
  return {
    setStatus: useMutation({ meta: { toast: 'toast.statusChanged' }, mutationFn: (s: ExerciseStatus) => exercises.setStatus(id, s), ...opts }),
    setActive: useMutation({ meta: { toast: 'toast.statusChanged' }, mutationFn: (a: boolean) => exercises.setActive(id, a), ...opts }),
    remove: useMutation({ meta: { toast: 'toast.deleted' }, mutationFn: () => exercises.remove(id), ...opts }),
    verify: useMutation({ meta: { toast: false }, mutationFn: () => exercises.verifySolution(id) }),
    addTest: useMutation({ meta: { toast: 'toast.saved' }, mutationFn: (input: TestFileInput) => exercises.addTest(id, input), ...opts }),
    updateTest: useMutation({ mutationFn: ({ testId, input }: { testId: string; input: Partial<TestFileInput> }) => exercises.updateTest(testId, input), ...opts }),
    removeTest: useMutation({ mutationFn: (testId: string) => exercises.removeTest(testId), ...opts }),
  }
}

export function useExerciseSubmissions(id: string) {
  const { exercises } = useDependencies()
  return useQuery({ queryKey: exerciseKeys.submissions(id), queryFn: () => exercises.exerciseSubmissions(id) })
}

/** Suivi en direct : rafraîchi toutes les 5 s tant que la page est ouverte. */
export function useLive(id: string) {
  const { exercises } = useDependencies()
  return useQuery({ queryKey: ['exercises', 'live', id], queryFn: () => exercises.live(id), refetchInterval: 5000 })
}

export function useReopen(exerciseId: string) {
  const { exercises } = useDependencies()
  const invalidate = useInvalidateManaged()
  return useMutation({ meta: { toast: 'toast.reopened' }, mutationFn: (studentId: string) => exercises.reopen(exerciseId, studentId), onSuccess: invalidate })
}
