import { describe, expect, it, vi } from 'vitest'

import { FakeIdentityRepository, makeUser } from '@/test/fake-identity'

import { makeIdentityUseCases } from './use-cases'

describe('identity use cases', () => {
  it('normalizes email on login', async () => {
    const repo = new FakeIdentityRepository(null, [makeUser()])
    await makeIdentityUseCases(repo).login('  ANA@Example.com ', 'Kokoye-Lanmè-2026!')
    expect(repo.calls).toEqual(['login:ana@example.com'])
  })
  it('trims register input', async () => {
    const repo = new FakeIdentityRepository()
    const r = await makeIdentityUseCases(repo).register({ email: ' New@X.co ', fullName: '  Jean  ', password: 'x' })
    expect(r.user).toMatchObject({ email: 'new@x.co', fullName: 'Jean', status: 'active' })
    expect(repo.calls).toEqual(['register:new@x.co:Jean'])
  })
  it('clamps the page size and drops blank searches', async () => {
    const repo = new FakeIdentityRepository()
    const spy = vi.spyOn(repo, 'listUsers')
    await makeIdentityUseCases(repo).listUsers({ offset: 0, limit: 1000, search: '   ' })
    expect(spy).toHaveBeenCalledWith({ offset: 0, limit: 100, search: undefined })
  })
})
