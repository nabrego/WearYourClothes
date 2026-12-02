const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export const GOOGLE_LOGIN_URL = `${API_URL}/auth/google/login`

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

function messagesFrom(detail: unknown): string[] {
  if (typeof detail === 'string') return [detail]
  if (Array.isArray(detail)) return detail.flatMap(messagesFrom)
  if (detail && typeof detail === 'object') {
    const record = detail as Record<string, unknown>
    if (typeof record.msg === 'string') return [record.msg]
    return Object.values(record).flatMap(messagesFrom)
  }
  return []
}

function fallbackMessage(status: number): string {
  if (status === 429) return 'Too many requests. Wait a minute, then try again.'
  if (status === 503) return 'This is temporarily unavailable. Try again in a moment.'
  if (status >= 500) return 'Something went wrong on our end. Try again in a moment.'
  return `Request failed with status ${status}.`
}

async function send<T>(path: string, init: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, { ...init, credentials: 'include' })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const message = messagesFrom(body?.detail).join(' ')
    throw new ApiError(response.status, message || fallbackMessage(response.status))
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

let csrfToken: Promise<string> | null = null

function getCsrfToken(): Promise<string> {
  csrfToken ??= send<{ csrf_token: string }>('/auth/csrf-token', {})
    .then(({ csrf_token }) => csrf_token)
    .catch((error: unknown) => {
      csrfToken = null
      throw error
    })
  return csrfToken
}

export function clearCsrfToken() {
  csrfToken = null
}

export function apiGet<T>(path: string): Promise<T> {
  return send<T>(path, {})
}

export async function apiWrite<T>(
  method: 'POST' | 'PATCH' | 'DELETE',
  path: string,
  body?: unknown,
): Promise<T> {
  const headers: Record<string, string> = { 'X-CSRF-Token': await getCsrfToken() }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  return send<T>(path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  })
}

export function errorMessage(error: unknown): string {
  if (error instanceof TypeError) return "Can't reach WearYourClothes. Check your connection and try again."
  return error instanceof Error ? error.message : 'Something went wrong. Try again.'
}
