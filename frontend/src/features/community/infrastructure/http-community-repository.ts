import { camelize, query } from '@/shared/lib/camelize'
import { http } from '@/shared/lib/http'

import type { CommunityRepository } from '../application/ports'
import type { CommunityInput, CommunityRequestInput, MembershipStatus, TopicInput } from '../domain/community'

const topicBody = (i: TopicInput) => ({ title: i.title, body: i.body, tags: i.tags, exercise_id: i.exerciseId ?? null,
  community_id: i.communityId ?? null })
const communityBody = (i: CommunityInput) => ({ name: i.name, description: i.description, visibility: i.visibility,
  archived: i.archived ?? null, manager_email: i.managerEmail ?? null, category: i.category ?? '',
  objective: i.objective ?? '', rules: i.rules ?? '' })
const requestBody = (i: CommunityRequestInput) => ({ name: i.name, description: i.description, visibility: i.visibility,
  category: i.category, objective: i.objective, rules: i.rules })
const C = '/community/communities/'
const R = '/community/creation-requests/'

export const httpCommunityRepository: CommunityRepository = {
  topics: async (p) => camelize(await http.get(`/community/topics/${query({ search: p.search, tag: p.tag, offset: p.offset, community: p.community })}`)),
  communities: async () => camelize(await http.get(C)),
  community: async (id) => camelize(await http.get(`${C}${id}/`)),
  createCommunity: async (i) => camelize(await http.post(C, communityBody(i))),
  updateCommunity: async (id, i) => camelize(await http.request(`${C}${id}/`, 'PUT', communityBody(i))),
  deleteCommunity: (id) => http.request(`${C}${id}/`, 'DELETE'),
  join: async (id) => (await http.post<{ membership_status: MembershipStatus }>(`${C}${id}/membership/`)).membership_status,
  requests: async (id, status) => camelize(await http.get(`${C}${id}/requests/${query({ status })}`)),
  decide: async (id, userId, approve) =>
    (await http.post<{ membership_status: MembershipStatus }>(`${C}${id}/requests/${userId}/`, { approve })).membership_status,
  creationRequests: async (status = 'pending') => camelize(await http.get(`${R}${query({ status })}`)),
  submitRequest: async (i) => camelize(await http.post(R, requestBody(i))),
  updateRequest: async (id, i) => camelize(await http.request(`${R}${id}/`, 'PUT', requestBody(i))),
  decideCreation: async (id, approve, reason) => camelize(await http.post(`${R}${id}/decision/`, { approve, reason: reason ?? '' })),
  setImage: (id, dataUrl) => http.request(`${C}${id}/image/`, 'PUT', { image: dataUrl }),
  leave: (id) => http.request(`${C}${id}/membership/`, 'DELETE'),
  members: async (id) => camelize(await http.get(`${C}${id}/members/`)),
  addMember: async (id, email) => camelize(await http.post(`${C}${id}/members/`, { email })),
  removeMember: (id, userId) => http.request(`${C}${id}/members/${userId}/`, 'DELETE'),
  topic: async (id) => camelize(await http.get(`/community/topics/${id}/`)),
  createTopic: async (i) => camelize(await http.post('/community/topics/', topicBody(i))),
  updateTopic: async (id, i) => camelize(await http.request(`/community/topics/${id}/`, 'PUT', topicBody(i))),
  deleteTopic: (id) => http.request(`/community/topics/${id}/`, 'DELETE'),
  moderate: async (id, changes) => camelize(await http.post(`/community/topics/${id}/moderate/`, changes)),
  markSolution: async (id, replyId) => camelize(await http.post(`/community/topics/${id}/solution/`, { reply_id: replyId })),
  reply: async (topicId, body) => camelize(await http.post(`/community/topics/${topicId}/replies/`, { body })),
  editReply: async (id, body) => camelize(await http.request(`/community/replies/${id}/`, 'PUT', { body })),
  deleteReply: (id) => http.request(`/community/replies/${id}/`, 'DELETE'),
  hideReply: async (id, hidden) => camelize(await http.post(`/community/replies/${id}/hide/`, { hidden })),
  thread: async (exerciseId, studentId) => camelize(await http.get(`/exercises/${exerciseId}/messages/${query({ student_id: studentId })}`)),
  send: async (exerciseId, content, studentId) =>
    camelize(await http.post(`/exercises/${exerciseId}/messages/`, { content, student_id: studentId ?? null })),
  inbox: async () => camelize(await http.get('/conversations/')),
  unread: async () => (await http.get<{ unread: number }>('/conversations/unread/')).unread,
  report: async (targetType, targetId, reason) => {
    await http.post('/reports/', { target_type: targetType, target_id: targetId, reason })
  },
}
