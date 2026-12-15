import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { useDependencies } from '@/app/dependencies-context'

export const learningKeys = {
  tree: ['learning', 'tree'] as const,
  progress: ['learning', 'progress'] as const,
  leaderboard: ['learning', 'leaderboard'] as const,
  students: ['learning', 'students'] as const,
  student: (id: string) => ['learning', 'student', id] as const,
  teachers: ['learning', 'teachers'] as const,
}

export function useTree() {
  const { learning } = useDependencies()
  return useQuery({ queryKey: learningKeys.tree, queryFn: () => learning.tree() })
}

export function useFolderActions() {
  const { learning } = useDependencies()
  const qc = useQueryClient()
  const onSuccess = () => qc.invalidateQueries({ queryKey: learningKeys.tree })
  return {
    create: useMutation({ mutationFn: (v: { name: string; parentId: string | null }) => learning.createFolder(v.name, v.parentId), onSuccess }),
    rename: useMutation({ mutationFn: (v: { id: string; name: string }) => learning.renameFolder(v.id, v.name), onSuccess }),
    move: useMutation({ mutationFn: (v: { id: string; parentId: string | null }) => learning.moveFolder(v.id, v.parentId), onSuccess }),
    remove: useMutation({ meta: { toast: 'toast.deleted' }, mutationFn: (id: string) => learning.deleteFolder(id), onSuccess }),
    place: useMutation({ mutationFn: (v: { exerciseId: string; folderId: string | null }) => learning.placeExercise(v.exerciseId, v.folderId), onSuccess }),
  }
}

export function useMyProgress() {
  const { learning } = useDependencies()
  return useQuery({ queryKey: learningKeys.progress, queryFn: () => learning.myProgress() })
}

export function useLeaderboard() {
  const { learning } = useDependencies()
  return useQuery({ queryKey: learningKeys.leaderboard, queryFn: () => learning.leaderboard() })
}

export function useStudents() {
  const { learning } = useDependencies()
  return useQuery({ queryKey: learningKeys.students, queryFn: () => learning.students(), refetchInterval: 30_000 })
}

export function useStudent(id: string) {
  const { learning } = useDependencies()
  return useQuery({ queryKey: learningKeys.student(id), queryFn: () => learning.student(id) })
}

export function useTeachers() {
  const { learning } = useDependencies()
  return useQuery({ queryKey: learningKeys.teachers, queryFn: () => learning.teachers() })
}
