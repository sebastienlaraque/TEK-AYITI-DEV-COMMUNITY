import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { errorMessage } from './error-message'
import { ApiError, NetworkError, request } from './http'

const json = (status: number, body?: unknown) =>
  new Response(body === undefined ? null : JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

describe('http client', () => {
  const fetchMock = vi.fn()
  beforeEach(() => {
    vi.stubGlobal('fetch', fetchMock)
    document.cookie = 'csrftoken=tok123'
  })
  afterEach(() => {
    fetchMock.mockReset()
    vi.unstubAllGlobals()
  })

  it('sends the CSRF header on unsafe methods only', async () => {
    fetchMock.mockImplementation(async () => json(200, { ok: true }))
    await request('/x/', { method: 'POST', body: { a: 1 } })
    await request('/y/')
    const [, post] = fetchMock.mock.calls[0] as [string, RequestInit]
    const [, get] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect((post.headers as Record<string, string>)['X-CSRFToken']).toBe('tok123')
    expect((get.headers as Record<string, string>)['X-CSRFToken']).toBeUndefined()
    expect(post.credentials).toBe('same-origin')
  })

  it('refreshes the session once on 401 then retries', async () => {
    fetchMock
      .mockResolvedValueOnce(json(401, { error: { code: 'not_authenticated', message: 'x', details: {} } }))
      .mockResolvedValueOnce(json(204))
      .mockResolvedValueOnce(json(200, { id: 1 }))
    await expect(request('/me/')).resolves.toEqual({ id: 1 })
    expect(fetchMock.mock.calls.map((c) => c[0])).toEqual(['/api/v1/me/', '/api/v1/auth/refresh/', '/api/v1/me/'])
  })

  it('raises ApiError with field errors from the central format', async () => {
    fetchMock.mockResolvedValue(json(400, { error: { code: 'weak_password', message: 'Trop court', details: { password: ['Trop court'] } } }))
    const err = await request('/auth/register/', { method: 'POST', body: {} }).catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect((err as ApiError).fieldErrors()).toEqual({ password: 'Trop court' })
  })

  it('maps fetch failures to NetworkError', async () => {
    fetchMock.mockRejectedValue(new TypeError('offline'))
    await expect(request('/x/')).rejects.toBeInstanceOf(NetworkError)
  })

  it('maps a failed CSRF bootstrap to NetworkError', async () => {
    document.cookie = 'csrftoken=; expires=Thu, 01 Jan 1970 00:00:00 GMT'
    fetchMock.mockRejectedValue(new TypeError('offline'))
    await expect(request('/auth/login/', { method: 'POST', body: {} })).rejects.toBeInstanceOf(NetworkError)
  })

  it('never crashes on a non-JSON success (misrouted API returning HTML)', async () => {
    fetchMock.mockResolvedValue(new Response('<!doctype html><html></html>', { status: 200, headers: { 'Content-Type': 'text/html' } }))
    const err = await request('/me/').catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect((err as ApiError).code).toBe('invalid_response')
  })

  it('returns undefined for an empty success body', async () => {
    fetchMock.mockResolvedValue(new Response('', { status: 200 }))
    await expect(request('/x/', { method: 'POST' })).resolves.toBeUndefined()
  })

  it('gives an empty message (generic text shown) for a non-JSON error page', async () => {
    fetchMock.mockResolvedValue(new Response('<html>Not Found</html>', { status: 404, statusText: '' }))
    const err = await request('/x/').catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect((err as ApiError).message).toBe('')
  })
})

describe('errorMessage', () => {
  const t = ((k: string) => k) as unknown as Parameters<typeof errorMessage>[1]
  it('falls back to the generic text when the API message is empty', () => {
    expect(errorMessage(new ApiError(404, { code: 'error', message: '', details: {} }), t)).toBe('common.unexpected')
    expect(errorMessage(new ApiError(400, { code: 'x', message: 'Trop court', details: {} }), t)).toBe('Trop court')
    expect(errorMessage(new NetworkError(), t)).toBe('common.network')
  })
})
