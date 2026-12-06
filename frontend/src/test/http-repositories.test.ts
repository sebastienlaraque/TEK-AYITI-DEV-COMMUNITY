import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { httpAdminRepository } from '@/features/admin/infrastructure/http-admin-repository'
import { httpCommunityRepository } from '@/features/community/infrastructure/http-community-repository'
import { httpIdentityRepository } from '@/features/identity/infrastructure/http-identity-repository'
import { httpLearningRepository } from '@/features/learning/infrastructure/http-learning-repository'
import { httpProjectsRepository } from '@/features/projects/infrastructure/http-projects-repository'

const USER = { id: '11111111-1111-4111-8111-111111111111', email: 'a@x.co', full_name: 'Ana', role: 'student', status: 'active', bio: '',
  preferred_language: 'fr', created_at: null, group_name: 'L1', avatar_version: 2 }

let calls: { url: string; method: string; body: unknown }[] = []

beforeEach(() => {
  calls = []
  document.cookie = 'csrftoken=tok'
  vi.stubGlobal('fetch', vi.fn(async (url: string, init: RequestInit = {}) => {
    calls.push({ url, method: init.method ?? 'GET', body: init.body ? JSON.parse(String(init.body)) : undefined })
    const payload = url.includes('avatar') ? { avatar_version: 3 }
      : url.includes('/me/') || url.includes('/auth/') || url.includes('/role/') || url.includes('/status/') ? USER
      : url.includes('unread') ? { unread: 4 }
      : url.includes('import/apply') ? { created: [{ id: 'x', title: 'T' }] }
      : url.includes('/users/?') ? { count: 1, results: [USER] }
      : { some_key: 1 }
    return new Response(init.method === 'DELETE' ? null : JSON.stringify(payload), { status: init.method === 'DELETE' ? 204 : 200 })
  }))
})
afterEach(() => vi.unstubAllGlobals())

const last = () => calls.at(-1)!

describe('HTTP repositories call the documented endpoints', () => {
  it('learning', async () => {
    expect(await httpLearningRepository.tree()).toEqual({ someKey: 1 })
    await httpLearningRepository.createFolder('A', null)
    expect(last()).toMatchObject({ url: '/api/v1/manage/folders/', method: 'POST', body: { name: 'A', parent_id: null } })
    await httpLearningRepository.updateFolder('f', { name: 'B', parentId: 'p', position: 2 })
    expect(last()).toMatchObject({ url: '/api/v1/manage/folders/f/', method: 'PATCH', body: { name: 'B', parent_id: 'p', position: 2 } })
    await httpLearningRepository.deleteFolder('f')
    expect(last().method).toBe('DELETE')
    await httpLearningRepository.placeExercise('e', null)
    expect(last()).toMatchObject({ url: '/api/v1/manage/exercises/e/folder/', method: 'PUT', body: { folder_id: null } })
    for (const fn of [httpLearningRepository.myProgress, httpLearningRepository.leaderboard, httpLearningRepository.students,
      () => httpLearningRepository.student('s'), httpLearningRepository.teachers]) await fn()
    expect(calls.map((c) => c.url)).toContain('/api/v1/tracking/students/s/')
  })

  it('community', async () => {
    const r = httpCommunityRepository
    await r.topics({ search: 'a', tag: 'py', offset: 20 })
    expect(last().url).toBe('/api/v1/community/topics/?search=a&tag=py&offset=20')
    await r.topic('t')
    await r.createTopic({ title: 'T', body: 'B', tags: ['x'] })
    expect(last().body).toEqual({ title: 'T', body: 'B', tags: ['x'], exercise_id: null, community_id: null })
    await r.updateTopic('t', { title: 'T', body: 'B', tags: [] })
    expect(last().method).toBe('PUT')
    await r.deleteTopic('t')
    await r.moderate('t', { locked: true })
    await r.markSolution('t', 'r')
    expect(last().body).toEqual({ reply_id: 'r' })
    await r.reply('t', 'x')
    await r.editReply('r', 'y')
    await r.deleteReply('r')
    await r.hideReply('r', true)
    await r.thread('e', 's')
    expect(last().url).toBe('/api/v1/exercises/e/messages/?student_id=s')
    await r.send('e', 'hello')
    expect(last().body).toEqual({ content: 'hello', student_id: null })
    await r.inbox()
    expect(await r.unread()).toBe(4)
    await r.report('topic', 't', 'spam')
    expect(last()).toMatchObject({ url: '/api/v1/reports/', body: { target_type: 'topic', target_id: 't', reason: 'spam' } })
  })

  it('projects', async () => {
    const r = httpProjectsRepository
    await r.list({ mine: true })
    expect(last().url).toBe('/api/v1/projects/?mine=1')
    const input = { title: 'T', summary: 'S', description: '', repoUrl: 'https://g.com', demoUrl: '', tech: ['Py'] }
    await r.create(input)
    expect(last().body).toEqual({ title: 'T', summary: 'S', description: '', repo_url: 'https://g.com', demo_url: '', tech: ['Py'] })
    await r.update('p', input)
    await r.get('p')
    await r.remove('p')
    await r.publish('p', true)
    await r.hide('p', false)
    await r.star('p')
    await r.addFeedback('p', 'bien')
    expect(last().body).toEqual({ body: 'bien' })
    await r.deleteFeedback('f')
    expect(last()).toMatchObject({ url: '/api/v1/projects/feedback/f/', method: 'DELETE' })
  })

  it('admin', async () => {
    const r = httpAdminRepository
    await r.dashboard()
    await r.reports('open')
    await r.resolve('x', 'hide', 'note')
    await r.audit('user', 50)
    expect(last().url).toBe('/api/v1/admin/audit/?action=user&offset=50')
    await r.settings()
    await r.saveSettings({ requireRegistrationApproval: true })
    expect(last()).toMatchObject({ method: 'PUT', body: { require_registration_approval: true } })
    await r.preview({ files: [{ path: 'a/test_a.py', content: 'x' }] })
    expect(last().body).toEqual({ files: [{ path: 'a/test_a.py', content: 'x' }], zip_base64: null })
    expect(await r.apply({ files: [] }, { k: { include: true, title: 'T', difficulty: 'easy', maxAttempts: 2 } }, null, true))
      .toEqual([{ id: 'x', title: 'T' }])
    expect(last().body).toMatchObject({ overrides: { k: { include: true, title: 'T', difficulty: 'easy', max_attempts: 2 } }, publish: true })
    await r.generate('c', 'p.py', true)
  })

  it('identity', async () => {
    const r = httpIdentityRepository
    expect((await r.currentUser())?.groupName).toBe('L1')
    await r.updateProfile({ groupName: 'L2' })
    expect(last().body).toEqual({ group_name: 'L2' })
    expect(await r.uploadAvatar('data:image/png;base64,AA')).toBe(3)
    await r.removeAvatar()
    await r.publicProfile('u')
    expect(last().url).toBe('/api/v1/users/u/profile/')
    await r.listUsers({ role: 'student', search: 'a', offset: 0, limit: 20 })
    await r.changeRole('u', 'mentor')
    await r.changeStatus('u', 'active')
  })
})
