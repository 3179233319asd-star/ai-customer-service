import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { ApiError } from '@/api/client'
import { createFeedback as createFeedbackApi } from '@/api/feedback'
import { createSession, deleteSession as deleteSessionApi, getSessionDetail, listSessions, updateSession } from '@/api/sessions'
import { streamChat, SseProtocolError, type ChatStreamEvent } from '@/api/sse'
import type {
  CreateFeedbackInput,
  Feedback,
  Message,
  SessionSummary,
} from '@/types/chat'

export type LoadStatus = 'idle' | 'loading' | 'ready' | 'error'
export type StreamStatus = 'idle' | 'connecting' | 'streaming' | 'completed' | 'stopped' | 'interrupted'

export interface UiMessage extends Message {
  clientId: string
  persisted: boolean
  streamStatus: StreamStatus
  streamError: string | null
  originalQuestion: string | null
  suggestions: string[]
}

function clientId(): string {
  return crypto.randomUUID()
}

function nowIso(): string {
  return new Date().toISOString()
}

function toUiMessage(message: Message): UiMessage {
  return {
    ...message,
    clientId: clientId(),
    persisted: true,
    streamStatus: 'completed',
    streamError: null,
    originalQuestion: null,
    suggestions: [],
  }
}

function createOptimisticMessage(role: 'user' | 'assistant', content: string, originalQuestion: string): UiMessage {
  return {
    uuid: '',
    role,
    content,
    user_uuid: role === 'user' ? 'pending' : null,
    parent_message_uuid: null,
    model_name: null,
    prompt_tokens: 0,
    completion_tokens: 0,
    latency_ms: null,
    finish_reason: null,
    citations: null,
    created_at: nowIso(),
    clientId: clientId(),
    persisted: false,
    streamStatus: role === 'assistant' ? 'connecting' : 'completed',
    streamError: null,
    originalQuestion,
    suggestions: [],
  }
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError || error instanceof SseProtocolError || error instanceof Error) {
    return error.message
  }
  return '会话流式响应失败。'
}

export const useConversationStore = defineStore('conversations', () => {
  const sessions = ref<SessionSummary[]>([])
  const selectedSessionUuid = ref<string | null>(null)
  const messages = ref<UiMessage[]>([])
  const loadStatus = ref<LoadStatus>('idle')
  const loadError = ref<string | null>(null)
  const streamStatus = ref<StreamStatus>('idle')
  const streamError = ref<string | null>(null)
  const lastHeartbeatAt = ref<string | null>(null)
  const feedbackByMessageUuid = ref<Record<string, Feedback>>({})
  const scrollTick = ref(0)

  let selectionRequestId = 0
  let activeController: AbortController | null = null
  let activeAssistantClientId: string | null = null
  let lastFailedQuestion: string | null = null
  let stopRequested = false

  const selectedSession = computed(() =>
    sessions.value.find((session) => session.uuid === selectedSessionUuid.value) ?? null,
  )

  async function loadSessions(): Promise<void> {
    loadStatus.value = 'loading'
    loadError.value = null
    try {
      const payload = await listSessions()
      sessions.value = payload.sessions
      loadStatus.value = 'ready'
    } catch (error) {
      loadStatus.value = 'error'
      loadError.value = errorMessage(error)
      throw error
    }
  }

  async function refreshSelectedDetail(requestId: number, sessionUuid: string): Promise<void> {
    const payload = await getSessionDetail(sessionUuid)
    if (selectionRequestId !== requestId || selectedSessionUuid.value !== sessionUuid) {
      return
    }
    messages.value = payload.messages.map(toUiMessage)
    const existingIndex = sessions.value.findIndex((item) => item.uuid === payload.session.uuid)
    if (existingIndex === -1) {
      sessions.value.unshift(payload.session)
    } else {
      sessions.value.splice(existingIndex, 1, payload.session)
    }
  }

  async function selectSession(sessionUuid: string): Promise<void> {
    if (activeController) {
      stopStream()
    }
    const requestId = ++selectionRequestId
    selectedSessionUuid.value = sessionUuid
    loadStatus.value = 'loading'
    loadError.value = null
    try {
      await refreshSelectedDetail(requestId, sessionUuid)
      if (selectionRequestId === requestId && selectedSessionUuid.value === sessionUuid) {
        loadStatus.value = 'ready'
      }
    } catch (error) {
      if (selectionRequestId === requestId) {
        loadStatus.value = 'error'
        loadError.value = errorMessage(error)
      }
      throw error
    }
  }

  async function createNewSession(title: string | null = null): Promise<void> {
    const created = await createSession({ title, channel: 'web' })
    sessions.value = [created, ...sessions.value.filter((item) => item.uuid !== created.uuid)]
    await selectSession(created.uuid)
  }

  async function deleteSession(sessionUuid: string): Promise<void> {
    await deleteSessionApi(sessionUuid)
    sessions.value = sessions.value.filter((item) => item.uuid !== sessionUuid)
    if (selectedSessionUuid.value === sessionUuid) {
      selectedSessionUuid.value = null
      messages.value = []
      streamStatus.value = 'idle'
      if (sessions.value.length > 0) {
        await selectSession(sessions.value[0].uuid)
      }
    }
  }

  function activeAssistant(): UiMessage | null {
    return messages.value.find((message) => message.clientId === activeAssistantClientId) ?? null
  }

  function applyEvent(event: ChatStreamEvent): void {
    const assistant = activeAssistant()
    if (!assistant) {
      return
    }
    if (event.event === 'metadata') {
      const userMessage = messages.value.find(
        (message) => message.role === 'user' && !message.persisted && message.originalQuestion === assistant.originalQuestion,
      )
      if (userMessage) {
        userMessage.uuid = event.data.user_message_uuid
        userMessage.persisted = true
        userMessage.user_uuid = userMessage.user_uuid === 'pending' ? null : userMessage.user_uuid
      }
      assistant.model_name = event.data.model_name
      assistant.citations = event.data.citations
      assistant.streamStatus = 'streaming'
      streamStatus.value = 'streaming'
      scrollTick.value++
      return
    }
    if (event.event === 'delta') {
      assistant.content += event.data.content
      assistant.streamStatus = 'streaming'
      streamStatus.value = 'streaming'
      scrollTick.value++
      return
    }
    if (event.event === 'heartbeat') {
      lastHeartbeatAt.value = nowIso()
      return
    }
    if (event.event === 'done') {
      assistant.uuid = event.data.assistant_message_uuid
      assistant.persisted = true
      assistant.model_name = event.data.model_name
      assistant.prompt_tokens = event.data.prompt_tokens
      assistant.completion_tokens = event.data.completion_tokens
      assistant.finish_reason = event.data.finish_reason
      assistant.citations = event.data.citations
      assistant.suggestions = event.data.suggestions ?? []
      assistant.streamStatus = 'completed'
      streamStatus.value = 'completed'
      scrollTick.value++
      return
    }
    if (event.event === 'error') {
      assistant.streamStatus = 'interrupted'
      assistant.streamError = event.data.message
      streamStatus.value = 'interrupted'
      streamError.value = event.data.message
      return
    }
    assistant.streamStatus = 'interrupted'
    assistant.streamError = 'Unknown stream event received.'
    streamStatus.value = 'interrupted'
    streamError.value = 'Unknown stream event received.'
  }

  function validateQuestion(content: string): string {
    if (!selectedSessionUuid.value) {
      throw new Error('请先选择一个会话再发送问题。')
    }
    const question = content.trim()
    if (!question) {
      throw new Error('Question must not be blank.')
    }
    if (question.length > 500) {
      throw new Error('Question must be at most 500 characters.')
    }
    if (activeController) {
      throw new Error('A response is already streaming.')
    }
    return question
  }

  async function sendQuestion(content: string): Promise<void> {
    const question = validateQuestion(content)
    const sessionUuid = selectedSessionUuid.value as string
    const controller = new AbortController()
    activeController = controller
    stopRequested = false
    streamStatus.value = 'connecting'
    streamError.value = null

    // Auto-title: name session after the first question
    let newTitle: string | null = null
    const idx = sessions.value.findIndex(s => s.uuid === sessionUuid)
    if (idx !== -1) {
      const currentSession = sessions.value[idx]
      if (!currentSession.title || currentSession.title === '未命名会话') {
        newTitle = question.length > 30 ? question.slice(0, 30) + '...' : question
        sessions.value.splice(idx, 1, { ...currentSession, title: newTitle })
        try {
          await updateSession(sessionUuid, newTitle)
        } catch {
          // Non-critical
        }
      }
    }

    const userMessage = createOptimisticMessage('user', question, question)
    const assistantMessage = createOptimisticMessage('assistant', '', question)
    activeAssistantClientId = assistantMessage.clientId
    messages.value.push(userMessage, assistantMessage)

    try {
      await streamChat(sessionUuid, question, {
        signal: controller.signal,
        onEvent: applyEvent,
      })
      lastFailedQuestion = null
      const currentRequestId = selectionRequestId
      void refreshSelectedDetail(currentRequestId, sessionUuid).then(() => {
        // Refresh may overwrite auto-title, restore it
        if (newTitle) {
          const si = sessions.value.findIndex(s => s.uuid === sessionUuid)
          if (si !== -1 && sessions.value[si].title !== newTitle) {
            sessions.value.splice(si, 1, { ...sessions.value[si], title: newTitle })
          }
        }
      }).catch(() => undefined)
    } catch (error) {
      const assistant = activeAssistant()
      if (assistant) {
        assistant.streamStatus = stopRequested ? 'stopped' : 'interrupted'
        assistant.streamError = stopRequested ? null : errorMessage(error)
      }
      streamStatus.value = stopRequested ? 'stopped' : 'interrupted'
      streamError.value = stopRequested ? null : errorMessage(error)
      lastFailedQuestion = question
    } finally {
      activeController = null
      activeAssistantClientId = null
      stopRequested = false
    }
  }

  function stopStream(): void {
    if (!activeController) {
      return
    }
    stopRequested = true
    activeController.abort()
  }

  async function retryLastQuestion(): Promise<void> {
    if (!lastFailedQuestion) {
      throw new Error('There is no interrupted question to retry.')
    }
    await sendQuestion(lastFailedQuestion)
  }

  function feedbackTarget(messageUuid: string): UiMessage | null {
    return messages.value.find((message) => message.uuid === messageUuid) ?? null
  }

  async function submitFeedback(messageUuid: string, input: CreateFeedbackInput): Promise<void> {
    const message = feedbackTarget(messageUuid)
    if (
      !message ||
      message.role !== 'assistant' ||
      !message.persisted ||
      message.streamStatus !== 'completed'
    ) {
      throw new Error('只能对已完成的助手回答提交反馈。')
    }
    if (feedbackByMessageUuid.value[messageUuid]) {
      throw new Error('这条回答已经提交过反馈。')
    }
    feedbackByMessageUuid.value[messageUuid] = await createFeedbackApi(messageUuid, input)
  }

  function dispose(): void {
    if (activeController) {
      stopRequested = true
      activeController.abort()
      activeController = null
    }
    activeAssistantClientId = null
    streamStatus.value = 'idle'
    streamError.value = null
  }

  function reset(): void {
    dispose()
    sessions.value = []
    selectedSessionUuid.value = null
    messages.value = []
    loadStatus.value = 'idle'
    loadError.value = null
    lastHeartbeatAt.value = null
    feedbackByMessageUuid.value = {}
    lastFailedQuestion = null
    selectionRequestId = 0
  }

  async function renameSession(sessionUuid: string, title: string): Promise<void> {
    const updated = await updateSession(sessionUuid, title)
    const idx = sessions.value.findIndex(s => s.uuid === sessionUuid)
    if (idx !== -1) sessions.value[idx] = updated
  }

  return {
    sessions,
    selectedSessionUuid,
    selectedSession,
    messages,
    loadStatus,
    loadError,
    streamStatus,
    streamError,
    lastHeartbeatAt,
    feedbackByMessageUuid,
    scrollTick,
    loadSessions,
    selectSession,
    createNewSession,
    deleteSession,
    sendQuestion,
    stopStream,
    retryLastQuestion,
    submitFeedback,
    renameSession,
    dispose,
    reset,
  }
})
