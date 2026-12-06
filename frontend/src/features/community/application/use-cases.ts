import type { TopicInput } from '../domain/community'
import type { CommunityRepository } from './ports'

export function makeCommunityUseCases(repo: CommunityRepository) {
  const clean = (i: TopicInput): TopicInput => ({ ...i, title: i.title.trim(), body: i.body.trim() })
  return {
    topics: (params: { search?: string; tag?: string; offset?: number }) => repo.topics(params),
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
