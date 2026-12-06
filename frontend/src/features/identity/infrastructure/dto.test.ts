import { describe, expect, it } from 'vitest'

import { toUser, toUserPage } from './dto'

const dto = {
  id: '11111111-1111-4111-8111-111111111111', email: 'ana@example.com', full_name: 'Ana Pierre', role: 'mentor',
  status: 'active', bio: '', preferred_language: 'ht', created_at: '2026-01-02T03:04:05Z',
}

describe('identity DTO mapping', () => {
  it('maps snake_case DTO to domain user', () => {
    const user = toUser(dto)
    expect(user).toMatchObject({ fullName: 'Ana Pierre', role: 'mentor', preferredLanguage: 'ht' })
    expect(user.createdAt?.toISOString()).toBe('2026-01-02T03:04:05.000Z')
  })
  it('rejects unknown roles from the API', () => {
    expect(() => toUser({ ...dto, role: 'root' })).toThrow()
  })
  it('maps pages', () => {
    expect(toUserPage({ count: 1, results: [{ ...dto, created_at: null }] }).results[0]?.createdAt).toBeNull()
  })
})
