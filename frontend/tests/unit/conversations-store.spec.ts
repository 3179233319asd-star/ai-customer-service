import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import { ApiError } from '@/api/client'
import { useConversationStore } from '@/stores/conversations'
import * as sessionsApi from '@/api/sessions'
import * as feedbackApi from '@/api/feedback'
import * as sseApi from '@/api/sse'
import type {
  ChatStreamEvent,
  Citation,
  Feedback,
  FeedbackCategory,
  MessageResponse,
  SessionDetailPayload,
  SessionListPayload,
  SessionSummary,
} from '@/types/chat'

vi.mock('@/api/sessions')
vi.mock('@/api/feedback')
vi.mock('@/api/sse')

const mockedSessions = vi.mocked(sessionsApi)
const mockedFeedback = vi.mocked(feedbackApi)
const mockedSse = vi.mocked(sseApi)

const citation: Citation = {
  citation_id: 'C1',
  document_uuid: 'doc-1',
  chunk_uuid: 'chunk-1',
  original_filename: 'refund.md',
  chunk_index: 0,
  vector_id: 'vec-1',
  page_number: null,
  section_title: 'Refunds',
  rank: 1,
  score: 0.91,
}

function session(uuid: string, overrides: Partial<SessionSummary> = {}): SessionSummary {
  return {
    uuid,
    title: `Session ${uuid}`,
    channel: 'web',
    status: 'active',
    message_count: 0,
    last_message_at: null,
    created_at: '2026-07-18T00:00:00Z',
    updated_at: '2026-07-18T00:00:00Z',
    ...overrides,
  }
}

function message(
  uuid: string,
  role: 'user' | 'assistant',
  content: string,
  overrides: Partial<MessageResponse> = {},
): MessageResponse {
  return {
    uuid,
    role,
    content,
    user_uuid: role === 'user' ? 'user-1' : null,
    parent_message_uuid: null,
    model_name: role === 'assistant' ? 'gpt-test' : null,
    prompt_tokens: 0,
    completion_tokens: 0,
    latency_ms: null,
    finish_reason: null,
    citations: null,
    created_at: '2026-07-18T00:00:00Z',
    ...overrides,
  }
}

function detail(uuid: string, messages: MessageResponse[] = []): SessionDetailPayload {
  return { session: session(uuid, { message_count: messages.length }), messages }
}

function listPayload(sessions: SessionSummary[]): SessionListPayload {
  return { sessions, total: sessions.length, limit: 100, offset: 0 }
}

beforeEach(() => {
  setActivePinia(createPinia())
  vi.resetAllMocks()
  mockedSessions.listSessions.mockResolvedValue(listPayload([]))
  mockedSessions.getSessionDetail.mockImplementation(async (uuid) => detail(uuid))
  mockedSessions.createSession.mockImplementation(async (input) => session('new-session', { title: input.title }))
  mockedFeedback.createFeedback.mockResolvedValue({
    uuid: 'feedback-1',
    message_uuid: 'assistant-1',
    rating: 5,
    category: 'helpful',
    comment: null,
    citation_id: null,
    citation_snapshot: null,
    created_at: '2026-07-18T00:00:00Z',
  })
  mockedSse.streamChat.mockResolvedValue(undefined)
})

describe('useConversationStore session lifecycle', () => {
  it('loads sessions and selects newly created sessions', async () => {
    mockedSessions.listSessions.mockResolvedValueOnce(listPayload([session('session-a')]))
    const store = useConversationStore()

    await store.loadSessions()
    await store.createNewSession('Refund help')

    expect(store.sessions.map((item) => item.uuid)).toEqual(['new-session', 'session-a'])
    expect(store.selectedSessionUuid).toBe('new-session')
    expect(mockedSessions.getSessionDetail).toHaveBeenCalledWith('new-session')
  })

  it('ignores stale detail responses from earlier selections', async () => {
    let resolveA!: (payload: SessionDetailPayload) => void
    mockedSessions.getSessionDetail.mockImplementation((uuid) => {
      if (uuid === 'session-a') {
        return new Promise((resolve) => {
          resolveA = resolve
        })
      }
      return Promise.resolve(detail('session-b', [message('b1', 'user', 'B')]))
    })
    const store = useConversationStore()

    const first = store.selectSession('session-a')
    await store.selectSession('session-b')
    resolveA(detail('session-a', [message('a1', 'user', 'A')]))
    await first

    expect(store.selectedSessionUuid).toBe('session-b')
    expect(store.messages.map((item) => item.uuid)).toEqual(['b1'])
  })

  it('aborts the active stream before selecting another session', async () => {
    let streamSignal: AbortSignal | null = null
    mockedSse.streamChat.mockImplementation((_sessionUuid, _content, options) => {
      streamSignal = options.signal
      return new Promise((resolve) => {
        options.signal.addEventListener('abort', () => resolve())
      })
    })
    const store = useConversationStore()
    await store.selectSession('session-a')

    const sendPromise = store.sendQuestion('Where is my refund?')
    await nextTick()
    await store.selectSession('session-b')
    await sendPromise

    expect(streamSignal?.aborted).toBe(true)
    expect(store.selectedSessionUuid).toBe('session-b')
  })
})

describe('useConversationStore streaming', () => {
  it('applies optimistic, metadata, delta, heartbeat, and done transitions in order', async () => {
    mockedSse.streamChat.mockImplementation(async (_sessionUuid, _content, options) => {
      const events: ChatStreamEvent[] = [
        {
          event: 'metadata',
          data: {
            retry: 3000,
            user_message_uuid: 'user-1',
            model_name: 'gpt-test',
            citations: [citation],
            retrieval_snapshot: {
              query: 'refund',
              top_k: 3,
              similarity_threshold: 0.1,
              candidates_considered: 3,
              returned_count: 1,
              embedding_model: 'embed',
              vector_collection: 'kb',
            },
          },
        },
        { event: 'delta', data: { content: 'Hello ' } },
        { event: 'heartbeat', data: { interval_seconds: 15 } },
        { event: 'delta', data: { content: 'there' } },
        {
          event: 'done',
          data: {
            assistant_message_uuid: 'assistant-1',
            model_name: 'gpt-test',
            prompt_tokens: 4,
            completion_tokens: 2,
            finish_reason: 'stop',
            citations: [citation],
            retrieval_snapshot: {
              query: 'refund',
              top_k: 3,
              similarity_threshold: 0.1,
              candidates_considered: 3,
              returned_count: 1,
              embedding_model: 'embed',
              vector_collection: 'kb',
            },
          },
        },
      ]
      for (const event of events) {
        await options.onEvent(event)
      }
    })
    const store = useConversationStore()
    await store.selectSession('session-a')
    mockedSessions.getSessionDetail.mockResolvedValue(
      detail('session-a', [
        message('user-1', 'user', 'Where is my refund?'),
        message('assistant-1', 'assistant', 'Hello there', {
          prompt_tokens: 4,
          completion_tokens: 2,
          finish_reason: 'stop',
          citations: [citation],
        }),
      ]),
    )

    await store.sendQuestion('Where is my refund?')

    expect(store.messages).toHaveLength(2)
    expect(store.messages[0]).toMatchObject({ uuid: 'user-1', role: 'user', persisted: true })
    expect(store.messages[1]).toMatchObject({
      uuid: 'assistant-1',
      role: 'assistant',
      content: 'Hello there',
      persisted: true,
      streamStatus: 'completed',
      citations: [citation],
      prompt_tokens: 4,
      completion_tokens: 2,
    })
    expect(store.lastHeartbeatAt).not.toBeNull()
    expect(store.streamStatus).toBe('completed')
  })

  it('rejects invalid send attempts and concurrent streams', async () => {
    const store = useConversationStore()

    await expect(store.sendQuestion('Hello')).rejects.toThrow('Select a conversation')
    await store.selectSession('session-a')
    await expect(store.sendQuestion('   ')).rejects.toThrow('Question must not be blank')
    await expect(store.sendQuestion('x'.repeat(501))).rejects.toThrow('Question must be at most 500 characters')

    mockedSse.streamChat.mockImplementationOnce(() => new Promise(() => undefined))
    void store.sendQuestion('First')
    await nextTick()
    await expect(store.sendQuestion('Second')).rejects.toThrow('A response is already streaming')
    store.dispose()
  })

  it('marks explicit stop differently from unexpected stream interruption and can retry', async () => {
    mockedSse.streamChat.mockImplementationOnce(async (_sessionUuid, _content, options) => {
      await options.onEvent({ event: 'delta', data: { content: 'partial' } })
      throw new ApiError('Stopped', 0, 'ABORT_ERR')
    })
    const store = useConversationStore()
    await store.selectSession('session-a')

    const promise = store.sendQuestion('Original question')
    store.stopStream()
    await promise

    expect(store.messages.at(-1)).toMatchObject({ content: 'partial', streamStatus: 'stopped' })
    expect(store.streamStatus).toBe('stopped')

    mockedSse.streamChat.mockImplementationOnce(async (_sessionUuid, content, options) => {
      expect(content).toBe('Original question')
      await options.onEvent({
        event: 'done',
        data: {
          assistant_message_uuid: 'assistant-retry',
          model_name: 'gpt-test',
          prompt_tokens: 1,
          completion_tokens: 1,
          finish_reason: 'stop',
          citations: [],
          retrieval_snapshot: {
            query: 'Original question',
            top_k: 1,
            similarity_threshold: 0,
            candidates_considered: 1,
            returned_count: 0,
            embedding_model: 'embed',
            vector_collection: 'kb',
          },
        },
      })
    })

    await store.retryLastQuestion()
    expect(mockedSse.streamChat).toHaveBeenCalledTimes(2)
  })
})

describe('useConversationStore feedback', () => {
  it('submits feedback only for completed persisted assistant messages once', async () => {
    const store = useConversationStore()
    await store.selectSession('session-a')
    store.messages.push(
      { ...message('user-1', 'user', 'Hi'), clientId: 'u1', persisted: true, streamStatus: 'completed', streamError: null, originalQuestion: null },
      { ...message('assistant-pending', 'assistant', 'Working'), uuid: '', clientId: 'a0', persisted: false, streamStatus: 'streaming', streamError: null, originalQuestion: 'Hi' },
      { ...message('assistant-1', 'assistant', 'Done'), clientId: 'a1', persisted: true, streamStatus: 'completed', streamError: null, originalQuestion: 'Hi' },
    )

    await expect(store.submitFeedback('user-1', { rating: 5, category: 'helpful', comment: null, citation_id: null })).rejects.toThrow('Feedback is only available')
    await expect(store.submitFeedback('', { rating: 5, category: 'helpful', comment: null, citation_id: null })).rejects.toThrow('Feedback is only available')

    await store.submitFeedback('assistant-1', {
      rating: 4,
      category: 'missing_citation' as FeedbackCategory,
      comment: 'Needs source',
      citation_id: 'C1',
    })

    expect(mockedFeedback.createFeedback).toHaveBeenCalledWith('assistant-1', {
      rating: 4,
      category: 'missing_citation',
      comment: 'Needs source',
      citation_id: 'C1',
    })
    expect(store.feedbackByMessageUuid['assistant-1']).toMatchObject({ uuid: 'feedback-1' } satisfies Partial<Feedback>)
    await expect(store.submitFeedback('assistant-1', { rating: 5, category: 'helpful', comment: null, citation_id: null })).rejects.toThrow('Feedback has already been submitted')
  })
})
