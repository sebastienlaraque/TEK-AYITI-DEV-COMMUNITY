import { describe, expect, it } from 'vitest'

import { makeUser } from '@/test/fake-identity'

import { firstName, hasRole, initials } from './user'

describe('user domain', () => {
  it('computes initials', () => {
    expect(initials('Ana Marie Pierre')).toBe('AP')
    expect(initials('  jean ')).toBe('J')
    expect(initials('')).toBe('?')
  })
  it('extracts first name', () => {
    expect(firstName('Ana Pierre')).toBe('Ana')
  })
  it('checks roles only for active users', () => {
    expect(hasRole(makeUser({ role: 'admin' }), 'admin')).toBe(true)
    expect(hasRole(makeUser({ role: 'admin', status: 'disabled' }), 'admin')).toBe(false)
    expect(hasRole(makeUser(), 'mentor', 'admin')).toBe(false)
    expect(hasRole(null, 'student')).toBe(false)
  })
})
