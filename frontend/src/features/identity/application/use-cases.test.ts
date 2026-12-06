import { describe, expect, it, vi } from 'vitest'

import { FakeIdentityRepository, makeUser } from '@/test/fake-identity'

import { makeIdentityUseCases } from './use-cases'

describe('identity use cases', () => {
  it('normalizes email on login and reset', async () => {
    const repo = new FakeIdentityRepository(null, [makeUser()])
    const uc = makeIdentityUseCases(repo)
    await uc.login('  ANA@Example.com ', 'Kokoye-Lanmè-2026!')
    await uc.requestPasswordReset(' Ana@Example.com')
    expect(repo.calls).toEqual(['login:ana@example.com', 'reset:ana@example.com'])
  })
  it('trims register input', async () => {
    const repo = new FakeIdentityRepository()
    const u = await makeIdentityUseCases(repo).register({ email: ' New@X.co ', fullName: '  Jean  ', password: 'x' })
    expect(u).toMatchObject({ email: 'new@x.co', fullName: 'Jean' })
  })
  it('clamps the page size and drops blank searches', async () => {
    const repo = new FakeIdentityRepository()
    const spy = vi.spyOn(repo, 'listUsers')
    await makeIdentityUseCases(repo).listUsers({ offset: 0, limit: 1000, search: '   ' })
    expect(spy).toHaveBeenCalledWith({ offset: 0, limit: 100, search: undefined })
  })
})
