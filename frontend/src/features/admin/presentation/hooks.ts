import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { useDependencies } from '@/app/dependencies-context'

import type { ImportChoice } from '../domain/admin'
import type { ImportSource } from '../application/ports'

export function useDashboard() {
  const { admin } = useDependencies()
  return useQuery({ queryKey: ['admin', 'dashboard'], queryFn: () => admin.dashboard(), refetchInterval: 60_000 })
}

export function useReports(status: string) {
  const { admin } = useDependencies()
  return useQuery({ queryKey: ['admin', 'reports', status], queryFn: () => admin.reports(status) })
}

export function useResolve() {
  const { admin } = useDependencies()
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (v: { id: string; decision: 'hide' | 'dismiss'; note?: string }) => admin.resolve(v.id, v.decision, v.note),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['admin'] }),
  })
}

export function useAudit(action: string, offset: number) {
  const { admin } = useDependencies()
  return useQuery({ queryKey: ['admin', 'audit', action, offset], queryFn: () => admin.audit(action, offset) })
}

export function useSettings() {
  const { admin } = useDependencies()
  return useQuery({ queryKey: ['admin', 'settings'], queryFn: () => admin.settings() })
}

export function useSaveSettings() {
  const { admin } = useDependencies()
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (v: { requireRegistrationApproval: boolean }) => admin.saveSettings(v),
    onSuccess: (data) => qc.setQueryData(['admin', 'settings'], data),
  })
}

export function useImport() {
  const { admin } = useDependencies()
  const qc = useQueryClient()
  return {
    preview: useMutation({ meta: { toast: false }, mutationFn: (s: ImportSource) => admin.preview(s) }),
    apply: useMutation({
      mutationFn: (v: { source: ImportSource; choices: Record<string, ImportChoice>; parentFolderId: string | null; publish: boolean }) =>
        admin.apply(v.source, v.choices, v.parentFolderId, v.publish),
      onSuccess: () => qc.invalidateQueries(),
    }),
  }
}

export function useExerciseMetadata() {
  const { admin } = useDependencies()
  return useMutation({
    meta: { toast: false }, mutationFn: (v: { source: ImportSource; exercisePath?: string; force?: boolean }) => admin.metadata(v.source, v.exercisePath, v.force),
  })
}

export function useGenerate() {
  const { admin } = useDependencies()
  return useMutation({ meta: { toast: false }, mutationFn: (v: { content: string; path: string; hidden: boolean }) => admin.generate(v.content, v.path, v.hidden) })
}
