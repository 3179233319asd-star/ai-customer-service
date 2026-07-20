import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  ApiError,
  request,
  setAccessTokenProvider,
  setUnauthorizedHandler,
} from '@/api/client'

const response = (body: unknown, status = 200): Response =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })

afterEach(() => {
  setAccessTokenProvider(null)
  setUnauthorizedHandler(null)
})

describe('request', () => {
  it('unwraps data from a successful backend envelope', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        response({
          success: true,
          code: 'OK',
          message: 'Loaded.',
          data: { uuid: 'session-1' },
          trace_id: 'trace-1',
        }),
      ),
    )

    await expect(request<{ uuid: string }>('/sessions')).resolves.toEqual({ uuid: 'session-1' })
  })

  it('adds the injected access token to requests', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      response({ success: true, code: 'OK', message: 'Loaded.', data: null, trace_id: null }),
    )
    vi.stubGlobal('fetch', fetchMock)
    setAccessTokenProvider(() => 'jwt-token')

    await request('/sessions')

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer jwt-token')
  })

  it('uses the API v1 prefix when no explicit API base URL is configured', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      response({ success: true, code: 'OK', message: 'Loaded.', data: null, trace_id: null }),
    )
    vi.stubEnv('VITE_API_BASE_URL', '')
    vi.stubGlobal('fetch', fetchMock)

    await request('/sessions')

    const [url] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/v1/sessions')
  })

  it('does not apply a JSON content type to FormData requests', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      response({ success: true, code: 'OK', message: 'Uploaded.', data: null, trace_id: null }),
    )
    vi.stubGlobal('fetch', fetchMock)
    const formData = new FormData()
    formData.append('file', new Blob(['content']), 'guide.txt')

    await request('/knowledge/documents', { method: 'POST', body: formData })

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(new Headers(init.headers).get('Content-Type')).toBeNull()
  })

  it('turns an error envelope into a typed API error', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        response(
          {
            success: false,
            code: 'VALIDATION_ERROR',
            message: 'Request validation failed.',
            data: { errors: [{ loc: ['body', 'content'] }] },
            trace_id: 'trace-2',
          },
          422,
        ),
      ),
    )

    const error = await request('/sessions').catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({
      status: 422,
      code: 'VALIDATION_ERROR',
      traceId: 'trace-2',
      details: { errors: [{ loc: ['body', 'content'] }] },
    })
  })

  it('calls the unauthorized handler once for a 401 response', async () => {
    const unauthorizedHandler = vi.fn()
    setUnauthorizedHandler(unauthorizedHandler)
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        response(
          { success: false, code: 'UNAUTHORIZED', message: 'Authentication required.', data: null, trace_id: null },
          401,
        ),
      ),
    )

    await expect(request('/sessions')).rejects.toBeInstanceOf(ApiError)

    expect(unauthorizedHandler).toHaveBeenCalledTimes(1)
  })

  it('throws a typed error for malformed successful responses', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('<html>proxy error</html>', { status: 200 })))

    const error = await request('/sessions').catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 200, code: 'INVALID_RESPONSE' })
  })
})
