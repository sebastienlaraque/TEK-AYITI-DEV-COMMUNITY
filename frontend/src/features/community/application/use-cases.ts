import type { ApprovalStatus, CommunityInput, CommunityRequestInput, TopicInput } from '../domain/community'
import type { CommunityRepository } from './ports'

export function makeCommunityUseCases(repo: CommunityRepository) {
  const clean = (i: TopicInput): TopicInput => ({ ...i, title: i.title.trim(), body: i.body.trim() })
  const cleanRequest = (i: CommunityRequestInput): CommunityRequestInput => ({
    ...i, name: i.name.trim(), description: i.description.trim(), category: i.category.trim(),
    objective: i.objective.trim(), rules: i.rules.trim(),
  })
  return {
    topics: (params: { search?: string; tag?: string; offset?: number; community?: string }) => repo.topics(params),
    communities: () => repo.communities(),
    community: (id: string) => repo.community(id),
    saveCommunity: (id: string | undefined, input: CommunityInput) => {
      const clean = { ...input, name: input.name.trim(), description: input.description.trim() }
      return id ? repo.updateCommunity(id, clean) : repo.createCommunity(clean)
    },
    deleteCommunity: (id: string) => repo.deleteCommunity(id),
    join: (id: string) => repo.join(id),
    requests: (id: string, status: 'pending' | 'approved' | 'rejected' = 'pending') => repo.requests(id, status),
    decide: (id: string, userId: string, approve: boolean) => repo.decide(id, userId, approve),
    creationRequests: (status: ApprovalStatus | 'all' = 'pending') => repo.creationRequests(status),
    submitRequest: (input: CommunityRequestInput) => repo.submitRequest(cleanRequest(input)),
    updateRequest: (id: string, input: CommunityRequestInput) => repo.updateRequest(id, cleanRequest(input)),
    decideCreation: (id: string, approve: boolean, reason?: string) => repo.decideCreation(id, approve, reason?.trim()),
    setImage: (id: string, dataUrl: string) => repo.setImage(id, dataUrl),
    leave: (id: string) => repo.leave(id),
    members: (id: string) => repo.members(id),
    addMember: (id: string, email: string) => repo.addMember(id, email.trim().toLowerCase()),
    removeMember: (id: string, userId: string) => repo.removeMember(id, userId),
    topic: (id: string) => repo.topic(id),
    createTopic: (input: TopicInput) => repo.createTopic(clean(input)),
    updateTopic: (id: string, input: TopicInput) => repo.updateTopic(id, clean(input)),
    deleteTopic: (id: string) => repo.deleteTopic(id),
    moderate: (id: string, changes: { pinned?: boolean; locked?: boolean; hidden?: boolean }) => repo.moderate(id, changes),
    markSolution: (id: string, replyId: string | null) => repo.markSolution(id, replyId),
    reply: (topicId: string, body: string) => repo.reply(topicId, body.trim()),
    editReply: (id: string, body: string) => repo.editReply(id, body.trim()),
    deleteReply: (id: string) => repo.deleteReply(id),
    hideReply: (id: string, hidden: boolean) => repo.hideReply(id, hidden),
    thread: (exerciseId: string, studentId?: string) => repo.thread(exerciseId, studentId),
    send: (exerciseId: string, content: string, studentId?: string) => repo.send(exerciseId, content.trim(), studentId),
    inbox: () => repo.inbox(),
    unread: () => repo.unread(),
    report: (targetType: 'topic' | 'reply' | 'project' | 'feedback', targetId: string, reason: string) =>
      repo.report(targetType, targetId, reason.trim()),
  }
}

export type CommunityUseCases = ReturnType<typeof makeCommunityUseCases>
