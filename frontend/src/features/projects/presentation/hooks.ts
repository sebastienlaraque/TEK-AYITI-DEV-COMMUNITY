import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { useDependencies } from '@/app/dependencies-context'

import type { ProjectInput } from '../domain/project'

export function useProjects(search: string, tech: string, mine: boolean, offset: number) {
  const { projects } = useDependencies()
  return useQuery({
    queryKey: ['projects', 'list', search, tech, mine, offset],
    queryFn: () => projects.list({ search: search || undefined, tech: tech || undefined, mine, offset }),
  })
}

export function useProject(id: string) {
  const { projects } = useDependencies()
  return useQuery({ queryKey: ['projects', 'one', id], queryFn: () => projects.get(id), enabled: !!id })
}

export function useProjectActions(id: string) {
  const { projects } = useDependencies()
  const qc = useQueryClient()
  const onSuccess = () => qc.invalidateQueries({ queryKey: ['projects'] })
  return {
    remove: useMutation({ meta: { toast: 'toast.deleted' }, mutationFn: () => projects.remove(id), onSuccess }),
    publish: useMutation({ mutationFn: (published: boolean) => projects.publish(id, published), onSuccess }),
    hide: useMutation({ mutationFn: (hidden: boolean) => projects.hide(id, hidden), onSuccess }),
    star: useMutation({ mutationFn: () => projects.star(id), onSuccess }),
    addFeedback: useMutation({ meta: { toast: 'toast.sent' }, mutationFn: (body: string) => projects.addFeedback(id, body), onSuccess }),
    deleteFeedback: useMutation({ meta: { toast: 'toast.deleted' }, mutationFn: (feedbackId: string) => projects.deleteFeedback(feedbackId), onSuccess }),
  }
}

export function useSaveProject() {
  const { projects } = useDependencies()
  const qc = useQueryClient()
  return useMutation({
    meta: { toast: 'toast.saved' }, mutationFn: ({ id, input }: { id?: string; input: ProjectInput }) => projects.save(id, input),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['projects'] }),
  })
}
