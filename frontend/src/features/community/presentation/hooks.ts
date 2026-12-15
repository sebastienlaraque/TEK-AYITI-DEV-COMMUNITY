import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { useDependencies } from '@/app/dependencies-context'

import type { ApprovalStatus, CommunityInput, CommunityRequestInput, TopicInput } from '../domain/community'

export const communityKeys = {
  topics: (search: string, tag: string, offset: number) => ['community', 'topics', search, tag, offset] as const,
  topic: (id: string) => ['community', 'topic', id] as const,
  thread: (exerciseId: string, studentId?: string) => ['community', 'thread', exerciseId, studentId ?? 'me'] as const,
  inbox: ['community', 'inbox'] as const,
  unread: ['community', 'unread'] as const,
}

export function useTopics(search: string, tag: string, offset: number, space = '') {
  const { community } = useDependencies()
  return useQuery({
    queryKey: [...communityKeys.topics(search, tag, offset), space],
    queryFn: () => community.topics({ search: search || undefined, tag: tag || undefined, offset, community: space || undefined }),
  })
}

export function useCommunities() {
  const { community } = useDependencies()
  return useQuery({ queryKey: ['community', 'spaces'], queryFn: () => community.communities() })
}

export function useCommunity(id: string) {
  const { community } = useDependencies()
  return useQuery({ queryKey: ['community', 'space', id], queryFn: () => community.community(id), enabled: !!id })
}

export function useCommunityMembers(id: string, enabled: boolean) {
  const { community } = useDependencies()
  return useQuery({ queryKey: ['community', 'space', id, 'members'], queryFn: () => community.members(id), enabled })
}

export function useJoinRequests(id: string, enabled: boolean) {
  const { community } = useDependencies()
  return useQuery({ queryKey: ['community', 'space', id, 'requests'], queryFn: () => community.requests(id), enabled })
}

/** Demandes de création de communauté (admin = toutes, professeur = les siennes). */
export function useCreationRequests(status: ApprovalStatus | 'all' = 'pending', enabled = true) {
  const { community } = useDependencies()
  return useQuery({ queryKey: ['community', 'creation-requests', status], queryFn: () => community.creationRequests(status), enabled })
}

export function useCreationRequestActions() {
  const { community } = useDependencies()
  const qc = useQueryClient()
  const onSuccess = () => qc.invalidateQueries({ queryKey: ['community'] })
  return {
    submit: useMutation({ meta: { toast: 'toast.requestSent' }, mutationFn: (input: CommunityRequestInput) => community.submitRequest(input), onSuccess }),
    update: useMutation({ mutationFn: (v: { id: string; input: CommunityRequestInput }) => community.updateRequest(v.id, v.input), onSuccess }),
    decide: useMutation({ mutationFn: (v: { id: string; approve: boolean; reason?: string }) => community.decideCreation(v.id, v.approve, v.reason), onSuccess }),
  }
}

export function useCommunityActions() {
  const { community } = useDependencies()
  const qc = useQueryClient()
  const onSuccess = () => qc.invalidateQueries({ queryKey: ['community'] })
  return {
    save: useMutation({ mutationFn: (v: { id?: string; input: CommunityInput }) => community.saveCommunity(v.id, v.input), onSuccess }),
    remove: useMutation({ meta: { toast: 'toast.deleted' }, mutationFn: (id: string) => community.deleteCommunity(id), onSuccess }),
    join: useMutation({ mutationFn: (id: string) => community.join(id), onSuccess }),
    decide: useMutation({ mutationFn: (v: { id: string; userId: string; approve: boolean }) => community.decide(v.id, v.userId, v.approve), onSuccess }),
    setImage: useMutation({ mutationFn: (v: { id: string; dataUrl: string }) => community.setImage(v.id, v.dataUrl), onSuccess }),
    leave: useMutation({ mutationFn: (id: string) => community.leave(id), onSuccess }),
    addMember: useMutation({ mutationFn: (v: { id: string; email: string }) => community.addMember(v.id, v.email), onSuccess }),
    removeMember: useMutation({ mutationFn: (v: { id: string; userId: string }) => community.removeMember(v.id, v.userId), onSuccess }),
  }
}

export function useTopic(id: string) {
  const { community } = useDependencies()
  return useQuery({ queryKey: communityKeys.topic(id), queryFn: () => community.topic(id) })
}

export function useSaveTopic() {
  const { community } = useDependencies()
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, input }: { id?: string; input: TopicInput }) => (id ? community.updateTopic(id, input) : community.createTopic(input)),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['community'] }),
  })
}

export function useTopicActions(id: string) {
  const { community } = useDependencies()
  const qc = useQueryClient()
  const onSuccess = () => qc.invalidateQueries({ queryKey: ['community'] })
  return {
    remove: useMutation({ meta: { toast: 'toast.deleted' }, mutationFn: () => community.deleteTopic(id), onSuccess }),
    moderate: useMutation({ mutationFn: (c: { pinned?: boolean; locked?: boolean; hidden?: boolean }) => community.moderate(id, c), onSuccess }),
    solution: useMutation({ mutationFn: (replyId: string | null) => community.markSolution(id, replyId), onSuccess }),
    reply: useMutation({ meta: { toast: 'toast.sent' }, mutationFn: (body: string) => community.reply(id, body), onSuccess }),
    editReply: useMutation({ mutationFn: (v: { id: string; body: string }) => community.editReply(v.id, v.body), onSuccess }),
    deleteReply: useMutation({ meta: { toast: 'toast.deleted' }, mutationFn: (replyId: string) => community.deleteReply(replyId), onSuccess }),
    hideReply: useMutation({ mutationFn: (v: { id: string; hidden: boolean }) => community.hideReply(v.id, v.hidden), onSuccess }),
  }
}

export function useThread(exerciseId: string, studentId?: string) {
  const { community } = useDependencies()
  const qc = useQueryClient()
  return useQuery({
    queryKey: communityKeys.thread(exerciseId, studentId),
    queryFn: async () => {
      const thread = await community.thread(exerciseId, studentId)
      void qc.invalidateQueries({ queryKey: communityKeys.unread })
      return thread
    },
    refetchInterval: 15_000,
  })
}

export function useSendMessage(exerciseId: string, studentId?: string) {
  const { community } = useDependencies()
  const qc = useQueryClient()
  return useMutation({
    meta: { toast: 'toast.sent' }, mutationFn: (content: string) => community.send(exerciseId, content, studentId),
    onSuccess: () => qc.invalidateQueries({ queryKey: communityKeys.thread(exerciseId, studentId) }),
  })
}

export function useInbox() {
  const { community } = useDependencies()
  return useQuery({ queryKey: communityKeys.inbox, queryFn: () => community.inbox(), refetchInterval: 30_000 })
}

/** Nombre de messages non lus (badge de la navigation), rafraîchi toutes les 60 s. */
export function useUnread(enabled: boolean) {
  const { community } = useDependencies()
  return useQuery({ queryKey: communityKeys.unread, queryFn: () => community.unread(), enabled, refetchInterval: 60_000 })
}

export function useReport() {
  const { community } = useDependencies()
  return useMutation({
    meta: { toast: 'toast.reported' }, mutationFn: (v: { targetType: 'topic' | 'reply' | 'project' | 'feedback'; targetId: string; reason: string }) =>
      community.report(v.targetType, v.targetId, v.reason),
  })
}
