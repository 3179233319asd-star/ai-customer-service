import { afterEach, describe, expect, it, vi } from 'vitest'
import { listSessions } from '@/api/admin'

const okResponse = (data: unknown) =>
  new Response(
    JSON.stringify({
      success: true,
      code: 'OK',
      message: 'Loaded.',
      data,
      trace_id: null,
    }),
    {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    },
  )

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('admin api', () => {
  it('builds filtered session list query parameters', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(okResponse({ sessions: [], total: 0, limit: 10, offset: 20 }))
    vi.stubGlobal('fetch', fetchMock)

    await listSessions({
      offset: 20,
      limit: 10,
      q: 'refund',
      status: 'closed',
      minRating: 4,
      sort: 'average_rating',
      order: 'asc',
    })

    const [url] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toContain('/admin/sessions?')
    expect(url).toContain('offset=20')
    expect(url).toContain('limit=10')
    expect(url).toContain('q=refund')
    expect(url).toContain('status=closed')
    expect(url).toContain('min_rating=4')
    expect(url).toContain('sort=average_rating')
    expect(url).toContain('order=asc')
  })
})
