import type { ApiResponse } from '@/types/api'

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code: string,
    public readonly traceId: string | null = null,
    public readonly details: unknown = null,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

export type AccessTokenProvider = () => string | null
export type UnauthorizedHandler = () => void

let accessTokenProvider: AccessTokenProvider | null = null
let unauthorizedHandler: UnauthorizedHandler | null = null

export function setAccessTokenProvider(provider: AccessTokenProvider | null): void {
  accessTokenProvider = provider
}

export function setUnauthorizedHandler(handler: UnauthorizedHandler | null): void {
  unauthorizedHandler = handler
}

export function getAccessToken(): string | null {
  return accessTokenProvider?.() ?? null
}

export function notifyUnauthorized(): void {
  unauthorizedHandler?.()
}

export function buildUrl(path: string): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  const baseUrl = import.meta.env.VITE_API_BASE_URL?.trim()

  return baseUrl ? `${baseUrl.replace(/\/+$/, '')}${normalizedPath}` : normalizedPath
}

function isFormData(body: BodyInit | null | undefined): body is FormData {
  return typeof FormData !== 'undefined' && body instanceof FormData
}

function isApiResponse(value: unknown): value is ApiResponse<unknown> {
  if (typeof value !== 'object' || value === null) {
    return false
  }

  const candidate = value as Record<string, unknown>
  return (
    typeof candidate.success === 'boolean' &&
    typeof candidate.code === 'string' &&
    typeof candidate.message === 'string' &&
    ('data' in candidate) &&
    (candidate.trace_id === null || typeof candidate.trace_id === 'string')
  )
}

async function readEnvelope(response: Response): Promise<ApiResponse<unknown>> {
  const payload = await response.text()
  let parsed: unknown

  try {
    parsed = JSON.parse(payload) as unknown
  } catch {
    throw new ApiError('The server returned an invalid JSON response.', response.status, 'INVALID_RESPONSE')
  }

  if (!isApiResponse(parsed)) {
    throw new ApiError('The server returned a malformed API response.', response.status, 'INVALID_RESPONSE')
  }

  return parsed
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  const token = accessTokenProvider?.()

  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  if (!isFormData(init.body) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  let response: Response
  try {
    response = await fetch(buildUrl(path), { ...init, headers })
  } catch {
    throw new ApiError('The network request failed.', 0, 'NETWORK_ERROR')
  }

  const envelope = await readEnvelope(response)
  if (response.status === 401) {
    notifyUnauthorized()
  }

  if (!response.ok || !envelope.success) {
    throw new ApiError(
      envelope.message,
      response.status,
      envelope.code,
      envelope.trace_id,
      envelope.data,
    )
  }

  return envelope.data as T
}
