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
    const r = await makeIdentityUseCases(repo).register({ email: ' New@X.co ', fullName: '  Jean  ', password: 'x' })
    expect(r).toEqual({ verificationRequired: true, email: 'new@x.co', codeSent: true })
    expect(repo.calls).toEqual(['register:new@x.co:Jean'])
  })
  it('normalizes the email and the OTP code', async () => {
    const repo = new FakeIdentityRepository()
    const uc = makeIdentityUseCases(repo)
    await uc.register({ email: 'new@x.co', fullName: 'Jean', password: 'x' })
    await uc.verifyEmail(' New@X.co ', ' 123 456 ')
    await uc.confirmPasswordReset('NEW@x.co', '123-456', 'p')
    expect(repo.calls.slice(1)).toEqual(['verify:new@x.co:123456', 'reset-confirm:new@x.co:p'])
  })
  it('clamps the page size and drops blank searches', async () => {
    const repo = new FakeIdentityRepository()
    const spy = vi.spyOn(repo, 'listUsers')
    await makeIdentityUseCases(repo).listUsers({ offset: 0, limit: 1000, search: '   ' })
    expect(spy).toHaveBeenCalledWith({ offset: 0, limit: 100, search: undefined })
  })
})
