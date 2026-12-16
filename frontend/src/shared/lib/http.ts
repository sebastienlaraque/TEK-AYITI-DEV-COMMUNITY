/** Client HTTP : cookies HttpOnly (same-origin), en-tête CSRF, renouvellement de session sur 401. */

export interface ApiErrorBody {
  code: string
  message: string
  details: Record<string, unknown>
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: Record<string, unknown>

  constructor(status: number, body: ApiErrorBody) {
    super(body.message)
    this.name = 'ApiError'
    this.status = status
    this.code = body.code
    this.details = body.details
  }

  /** Messages d'erreur par champ renvoyés par l'API (validation DRF ou erreurs de domaine). */
  fieldErrors(): Record<string, string> {
    const out: Record<string, string> = {}
    for (const [field, value] of Object.entries(this.details)) {
      const first = Array.isArray(value) ? value[0] : value
      if (typeof first === 'string') out[field] = first
    }
    return out
  }
}

export class NetworkError extends Error {
  constructor() {
    super('network')
    this.name = 'NetworkError'
  }
}

const SAFE = new Set(['GET', 'HEAD', 'OPTIONS'])
const BASE = '/api/v1'

function readCookie(name: string): string | undefined {
  const raw = document.cookie
    .split('; ')
    .find((c) => c.startsWith(`${name}=`))
    ?.slice(name.length + 1)
  return raw ? decodeURIComponent(raw) : undefined
}

async function ensureCsrf(): Promise<string> {
  let token = readCookie('csrftoken')
  if (!token) {
    try {
      await fetch(`${BASE}/auth/csrf/`, { credentials: 'same-origin' })
    } catch {
      throw new NetworkError() // serveur injoignable : message « réseau » plutôt qu'une erreur brute du navigateur
    }
    token = readCookie('csrftoken')
  }
  return token ?? ''
}

/**
 * Erreur lisible même si la réponse n'est pas le JSON de l'API (page HTML d'un hébergeur, proxy mal configuré) :
 * le message est alors vide et `errorMessage` affiche le texte générique traduit.
 */
async function parseError(res: Response): Promise<ApiError> {
  try {
    const body = (await res.json()) as { error?: ApiErrorBody; detail?: string } | null
    if (body?.error) return new ApiError(res.status, body.error)
    return new ApiError(res.status, { code: 'error', message: typeof body?.detail === 'string' ? body.detail : '', details: {} })
  } catch {
    return new ApiError(res.status, { code: 'error', message: '', details: {} })
  }
}

/** Corps d'une réponse réussie : vide → undefined ; non-JSON (API mal routée) → erreur explicite, jamais un plantage. */
async function parseBody<T>(res: Response): Promise<T> {
  const text = await res.text()
  if (!text) return undefined as T
  try {
    return JSON.parse(text) as T
  } catch {
    throw new ApiError(502, { code: 'invalid_response', message: '', details: {} })
  }
}

let refreshing: Promise<boolean> | null = null

/** Renouvelle le cookie d'accès (aussi utilisé par le WebSocket du live coding quand sa session expire). */
export async function refreshSession(): Promise<boolean> {
  refreshing ??= (async () => {
    try {
      const res = await fetch(`${BASE}/auth/refresh/`, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'X-CSRFToken': await ensureCsrf() },
      })
      return res.ok
    } finally {
      queueMicrotask(() => (refreshing = null))
    }
  })()
  return refreshing
}

const NO_REFRESH = ['/auth/login/', '/auth/register/', '/auth/refresh/', '/auth/logout/']

export async function request<T>(path: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  const method = (init.method ?? 'GET').toUpperCase()
  const send = async (): Promise<Response> => {
    const headers: Record<string, string> = { Accept: 'application/json' }
    if (init.body !== undefined) headers['Content-Type'] = 'application/json'
    if (!SAFE.has(method)) headers['X-CSRFToken'] = await ensureCsrf()
    try {
      return await fetch(`${BASE}${path}`, {
        method,
        headers,
        credentials: 'same-origin',
        body: init.body === undefined ? null : JSON.stringify(init.body),
      })
    } catch {
      throw new NetworkError()
    }
  }

  let res = await send()
  if (res.status === 401 && !NO_REFRESH.includes(path) && (await refreshSession())) {
    res = await send()
  }
  if (!res.ok) throw await parseError(res)
  if (res.status === 204 || res.status === 202) return undefined as T
  return parseBody<T>(res)
}

export const http = {
  request: <T = void>(path: string, method: string, body?: unknown) => request<T>(path, { method, body }),
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) => request<T>(path, { method: 'POST', body }),
  patch: <T>(path: string, body?: unknown) => request<T>(path, { method: 'PATCH', body }),
}
