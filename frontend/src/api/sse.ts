import { ApiError, getAccessToken, notifyUnauthorized } from '@/api/client'
import type {
  ChatStreamEvent,
  StreamDeltaEvent,
  StreamDoneEvent,
  StreamErrorEvent,
  StreamHeartbeatEvent,
  StreamMetadataEvent,
} from '@/types/chat'

export type { ChatStreamEvent } from '@/types/chat'

type SseEventName = ChatStreamEvent['event']

const KNOWN_EVENTS = new Set<SseEventName>(['metadata', 'delta', 'heartbeat', 'done', 'error'])

export class SseProtocolError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'SseProtocolError'
  }
}

export interface StreamChatOptions {
  signal: AbortSignal
  onEvent: (event: ChatStreamEvent) => void | Promise<void>
}

interface RawSseEvent {
  event: string
  data: string
}

function buildUrl(path: string): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  const baseUrl = import.meta.env.VITE_API_BASE_URL?.trim()
  return baseUrl ? `${baseUrl.replace(/\/+$/, '')}${normalizedPath}` : normalizedPath
}

function parseRawEvent(raw: string): RawSseEvent | null {
  let event = 'message'
  const dataLines: string[] = []

  for (const line of raw.split('\n')) {
    if (!line || line.startsWith(':')) {
      continue
    }
    const separatorIndex = line.indexOf(':')
    const field = separatorIndex === -1 ? line : line.slice(0, separatorIndex)
    let value = separatorIndex === -1 ? '' : line.slice(separatorIndex + 1)
    if (value.startsWith(' ')) {
      value = value.slice(1)
    }

    if (field === 'event') {
      event = value
    } else if (field === 'data') {
      dataLines.push(value)
    }
  }

  if (dataLines.length === 0) {
    return null
  }

  return { event, data: dataLines.join('\n') }
}

function toChatStreamEvent(raw: RawSseEvent): ChatStreamEvent {
  if (!KNOWN_EVENTS.has(raw.event as SseEventName)) {
    throw new SseProtocolError(`Unknown SSE event: ${raw.event}`)
  }

  let data: unknown
  try {
    data = JSON.parse(raw.data) as unknown
  } catch (error) {
    throw new SseProtocolError(error instanceof Error ? error.message : 'Invalid SSE JSON payload.')
  }

  switch (raw.event) {
    case 'metadata':
      return { event: 'metadata', data: data as StreamMetadataEvent }
    case 'delta':
      return { event: 'delta', data: data as StreamDeltaEvent }
    case 'heartbeat':
      return { event: 'heartbeat', data: data as StreamHeartbeatEvent }
    case 'done':
      return { event: 'done', data: data as StreamDoneEvent }
    case 'error':
      return { event: 'error', data: data as StreamErrorEvent }
    default:
      throw new SseProtocolError(`Unknown SSE event: ${raw.event}`)
  }
}

function normalizeChunk(chunk: string, pendingCarriageReturn: { value: boolean }): string {
  let text = chunk
  if (pendingCarriageReturn.value) {
    text = `\r${text}`
    pendingCarriageReturn.value = false
  }
  if (text.endsWith('\r')) {
    pendingCarriageReturn.value = true
    text = text.slice(0, -1)
  }
  return text.replace(/\r\n/g, '\n').replace(/\r/g, '\n')
}

export async function* parseSseStream(
  stream: ReadableStream<Uint8Array>,
): AsyncGenerator<ChatStreamEvent> {
  const reader = stream.getReader()
  const decoder = new TextDecoder()
  const pendingCarriageReturn = { value: false }
  let buffer = ''

  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) {
        break
      }

      buffer += normalizeChunk(decoder.decode(value, { stream: true }), pendingCarriageReturn)
      let delimiterIndex = buffer.indexOf('\n\n')
      while (delimiterIndex !== -1) {
        const rawBlock = buffer.slice(0, delimiterIndex)
        buffer = buffer.slice(delimiterIndex + 2)
        const rawEvent = parseRawEvent(rawBlock)
        if (rawEvent) {
          yield toChatStreamEvent(rawEvent)
        }
        delimiterIndex = buffer.indexOf('\n\n')
      }
    }

    buffer += normalizeChunk(decoder.decode(), pendingCarriageReturn)
    if (pendingCarriageReturn.value) {
      buffer += '\n'
      pendingCarriageReturn.value = false
    }
    if (buffer.trim()) {
      const rawEvent = parseRawEvent(buffer)
      if (rawEvent) {
        yield toChatStreamEvent(rawEvent)
      }
    }
  } finally {
    reader.releaseLock()
  }
}

async function readApiError(response: Response): Promise<ApiError> {
  try {
    const envelope = await response.json() as {
      code?: unknown
      message?: unknown
      trace_id?: unknown
      data?: unknown
    }
    return new ApiError(
      typeof envelope.message === 'string' ? envelope.message : 'The stream request failed.',
      response.status,
      typeof envelope.code === 'string' ? envelope.code : 'STREAM_REQUEST_FAILED',
      typeof envelope.trace_id === 'string' ? envelope.trace_id : null,
      envelope.data ?? null,
    )
  } catch {
    return new ApiError('The stream request failed.', response.status, 'STREAM_REQUEST_FAILED')
  }
}

export async function streamChat(
  sessionUuid: string,
  content: string,
  options: StreamChatOptions,
): Promise<void> {
  const headers = new Headers({
    Accept: 'text/event-stream',
    'Content-Type': 'application/json',
  })
  const token = getAccessToken()
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  const response = await fetch(
    buildUrl(`/sessions/${encodeURIComponent(sessionUuid)}/chat/stream`),
    {
      method: 'POST',
      headers,
      body: JSON.stringify({ content }),
      signal: options.signal,
    },
  )

  if (!response.ok) {
    if (response.status === 401) {
      notifyUnauthorized()
    }
    throw await readApiError(response)
  }
  if (!response.body) {
    throw new SseProtocolError('The stream response did not include a readable body.')
  }

  let receivedDone = false
  for await (const event of parseSseStream(response.body)) {
    if (event.event === 'done') {
      receivedDone = true
    }
    await options.onEvent(event)
    if (event.event === 'error') {
      throw new ApiError(event.data.message, response.status, event.data.code)
    }
  }

  if (!receivedDone) {
    throw new SseProtocolError('The stream ended before a done event.')
  }
}
