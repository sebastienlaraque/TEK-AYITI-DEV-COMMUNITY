import type { Page } from '@/features/identity/domain/user'

import type { Conversation, Message, Reply, Thread, Topic, TopicInput, TopicSummary } from '../domain/community'

export interface CommunityRepository {
  topics(params: { search?: string; tag?: string; offset?: number }): Promise<Page<TopicSummary>>
  topic(id: string): Promise<Topic>
  createTopic(input: TopicInput): Promise<Topic>
  updateTopic(id: string, input: TopicInput): Promise<Topic>
  deleteTopic(id: string): Promise<void>
  moderate(id: string, changes: { pinned?: boolean; locked?: boolean; hidden?: boolean }): Promise<Topic>
  markSolution(id: string, replyId: string | null): Promise<Topic>
  reply(topicId: string, body: string): Promise<Reply>
  editReply(id: string, body: string): Promise<Reply>
  deleteReply(id: string): Promise<void>
  hideReply(id: string, hidden: boolean): Promise<Reply>
  thread(exerciseId: string, studentId?: string): Promise<Thread>
  send(exerciseId: string, content: string, studentId?: string): Promise<Message>
  inbox(): Promise<Conversation[]>
  unread(): Promise<number>
  report(targetType: 'topic' | 'reply' | 'project' | 'feedback', targetId: string, reason: string): Promise<void>
}
