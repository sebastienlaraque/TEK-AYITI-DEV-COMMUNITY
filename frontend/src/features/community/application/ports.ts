import type { Page } from '@/features/identity/domain/user'

import type { ApprovalStatus, Author, Community, CommunityInput, CommunityRequestInput, JoinRequest, MembershipStatus, Conversation, Message, Reply, Thread, Topic, TopicInput, TopicSummary } from '../domain/community'

export interface CommunityRepository {
  topics(params: { search?: string; tag?: string; offset?: number; community?: string }): Promise<Page<TopicSummary>>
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
  communities(): Promise<Community[]>
  community(id: string): Promise<Community>
  createCommunity(input: CommunityInput): Promise<Community>
  updateCommunity(id: string, input: CommunityInput): Promise<Community>
  deleteCommunity(id: string): Promise<void>
  join(id: string): Promise<MembershipStatus>
  requests(id: string, status: MembershipStatus): Promise<JoinRequest[]>
  creationRequests(status?: ApprovalStatus | 'all'): Promise<Community[]>
  submitRequest(input: CommunityRequestInput): Promise<Community>
  updateRequest(id: string, input: CommunityRequestInput): Promise<Community>
  decideCreation(id: string, approve: boolean, reason?: string): Promise<Community>
  decide(id: string, userId: string, approve: boolean): Promise<MembershipStatus>
  setImage(id: string, dataUrl: string): Promise<void>
  leave(id: string): Promise<void>
  members(id: string): Promise<Author[]>
  addMember(id: string, email: string): Promise<Author>
  removeMember(id: string, userId: string): Promise<void>
  report(targetType: 'topic' | 'reply' | 'project' | 'feedback', targetId: string, reason: string): Promise<void>
}
