import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, setAccessTokenProvider, setUnauthorizedHandler } from '@/api/client'
import {
  parseSseStream,
  SseProtocolError,
  streamChat,
  type ChatStreamEvent,
} from '@/api/sse'

afterEach(() => {
  setAccessTokenProvider(null)
  setUnauthorizedHandler(null)
})

function byteStream(chunks: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder()
  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(encoder.encode(chunk))
      }
      controller.close()
    },
  })
}

async function collect(stream: ReadableStream<Uint8Array>): Promise<ChatStreamEvent[]> {
  const events: ChatStreamEvent[] = []
  for await (const event of parseSseStream(stream)) {
    events.push(event)
  }
  return events
}

describe('parseSseStream', () => {
  it('parses split CRLF events and flushes the final buffer', async () => {
    const stream = byteStream([
      'event: metadata\r\nda',
      'ta: {"session_uuid":"s1","user_message_uuid":"u1","model_name":"m","citations":[],"retrieval_snapshot":{"query":"q","top_k":3,"similarity_threshold":0.1,"candidates_considered":3,"returned_count":1,"embedding_model":"e","vector_collection":"v"}}\r',
      '\n\r\nevent: delta\ndata: {"content":"Hel"}\n\n',
      'event: delta\ndata: {"content":"lo"}\n\nevent: done\ndata: {"assistant_message_uuid":"a1","model_name":"m","finish_reason":"stop","prompt_tokens":4,"completion_tokens":2,"citations":[],"retrieval_snapshot":{"query":"q","top_k":3,"similarity_threshold":0.1,"candidates_considered":3,"returned_count":1,"embedding_model":"e","vector_collection":"v"}}',
    ])

    const events = await collect(stream)

    expect(events.map((event) => event.event)).toEqual(['metadata', 'delta', 'delta', 'done'])
  })

  it('combines repeated data lines before JSON parsing', async () => {
    const stream = byteStream(['event: delta\ndata: {"content":\ndata: "Hello"}\n\n'])

    await expect(collect(stream)).resolves.toMatchObject([{ event: 'delta', data: { content: 'Hello' } }])
  })

  it('rejects unknown event names', async () => {
    const stream = byteStream(['event: surprise\ndata: {}\n\n'])

    await expect(collect(stream)).rejects.toBeInstanceOf(SseProtocolError)
  })

  it('rejects malformed JSON with a protocol error', async () => {
    const stream = byteStream(['event: delta\ndata: {"content":\n\n'])

    await expect(collect(stream)).rejects.toMatchObject({ name: 'SseProtocolError' })
  })
})

describe('streamChat', () => {
  it('posts authorized JSON and forwards the abort signal', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response('event: done\ndata: {"assistant_message_uuid":"a1","model_name":"m","finish_reason":"stop","prompt_tokens":1,"completion_tokens":1,"citations":[],"retrieval_snapshot":{"query":"q","top_k":1,"similarity_threshold":0,"candidates_considered":1,"returned_count":0,"embedding_model":"e","vector_collection":"v"}}\n\n', {
        status: 200,
        headers: { 'Content-Type': 'text/event-stream' },
      }),
    )
    vi.stubGlobal('fetch', fetchMock)
    setAccessTokenProvider(() => 'jwt-token')
    const controller = new AbortController()
    const onEvent = vi.fn()

    await streamChat('session 1', 'How?', { signal: controller.signal, onEvent })

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toContain('/sessions/session%201/chat/stream')
    expect(init.method).toBe('POST')
    expect(init.signal).toBe(controller.signal)
    expect(JSON.parse(String(init.body))).toEqual({ content: 'How?' })
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer jwt-token')
    expect(new Headers(init.headers).get('Accept')).toBe('text/event-stream')
    expect(onEvent).toHaveBeenCalledWith(expect.objectContaining({ event: 'done' }))
  })

  it('rejects non-2xx JSON envelopes as ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            success: false,
            code: 'VALIDATION_ERROR',
            message: 'Too long.',
            data: null,
            trace_id: 'trace-422',
          }),
          { status: 422, headers: { 'Content-Type': 'application/json' } },
        ),
      ),
    )

    await expect(
      streamChat('s1', 'How?', { signal: new AbortController().signal, onEvent: vi.fn() }),
    ).rejects.toBeInstanceOf(ApiError)
  })

  it('invokes the unauthorized handler for 401 stream responses', async () => {
    const unauthorized = vi.fn()
    setUnauthorizedHandler(unauthorized)
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            success: false,
            code: 'AUTHENTICATION_REQUIRED',
            message: 'Sign in.',
            data: null,
            trace_id: 'trace-401',
          }),
          { status: 401, headers: { 'Content-Type': 'application/json' } },
        ),
      ),
    )

    await expect(
      streamChat('s1', 'How?', { signal: new AbortController().signal, onEvent: vi.fn() }),
    ).rejects.toBeInstanceOf(ApiError)
    expect(unauthorized).toHaveBeenCalledOnce()
  })

  it('rejects EOF without done as a protocol error', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response('event: delta\ndata: {"content":"partial"}\n\n', { status: 200 })),
    )

    await expect(
      streamChat('s1', 'How?', { signal: new AbortController().signal, onEvent: vi.fn() }),
    ).rejects.toBeInstanceOf(SseProtocolError)
  })

  it('surfaces in-stream error events as ApiError without masking them as EOF', async () => {
    const onEvent = vi.fn()
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response('event: error\ndata: {"code":"ServiceUnavailable","message":"Chat stream failed."}\n\n', {
          status: 200,
          headers: { 'Content-Type': 'text/event-stream' },
        }),
      ),
    )

    const error = await streamChat('s1', 'How?', {
      signal: new AbortController().signal,
      onEvent,
    }).catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({
      status: 200,
      code: 'ServiceUnavailable',
      message: 'Chat stream failed.',
    })
    expect(onEvent).toHaveBeenCalledWith(expect.objectContaining({ event: 'error' }))
  })
})
