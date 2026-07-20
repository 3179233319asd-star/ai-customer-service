import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ChatWorkbenchView from '@/views/ChatWorkbenchView.vue'
import { useAuthStore } from '@/stores/auth'
import { useConversationStore } from '@/stores/conversations'
import type { Citation } from '@/types/chat'

const routerPush = vi.fn()
const routerReplace = vi.fn()

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: routerPush, replace: routerReplace }),
}))

const citation: Citation = {
  citation_id: 'C1',
  document_uuid: 'doc-1',
  chunk_uuid: 'chunk-1',
  original_filename: 'refund-policy.txt',
  chunk_index: 0,
  vector_id: 'vec-1',
  page_number: null,
  section_title: 'Refunds',
  rank: 1,
  score: 0.92,
}

beforeEach(() => {
  setActivePinia(createPinia())
  routerPush.mockReset()
  routerReplace.mockReset()
})

describe('ChatWorkbenchView', () => {
  it('loads sessions, renders safe text, sends, stops, shows citations, submits feedback, and disposes', async () => {
    const store = useConversationStore()
    const auth = useAuthStore()
    vi.spyOn(store, 'loadSessions').mockResolvedValue()
    vi.spyOn(store, 'selectSession').mockResolvedValue()
    vi.spyOn(store, 'createNewSession').mockResolvedValue()
    vi.spyOn(store, 'sendQuestion').mockResolvedValue()
    vi.spyOn(store, 'stopStream').mockImplementation(() => undefined)
    vi.spyOn(store, 'submitFeedback').mockResolvedValue()
    vi.spyOn(store, 'dispose').mockImplementation(() => undefined)
    vi.spyOn(auth, 'logout').mockResolvedValue()

    store.sessions.push({
      uuid: 'session-a',
      title: 'Refund help',
      channel: 'web',
      status: 'active',
      message_count: 2,
      last_message_at: null,
      created_at: '2026-07-18T00:00:00Z',
      updated_at: '2026-07-18T00:00:00Z',
    })
    store.selectedSessionUuid = 'session-a'
    store.messages.push(
      {
        uuid: 'user-1',
        role: 'user',
        content: '<img src=x onerror=alert(1)>',
        user_uuid: 'user-1',
        parent_message_uuid: null,
        model_name: null,
        prompt_tokens: 0,
        completion_tokens: 0,
        latency_ms: null,
        finish_reason: null,
        citations: null,
        created_at: '2026-07-18T00:00:00Z',
        clientId: 'client-user',
        persisted: true,
        streamStatus: 'completed',
        streamError: null,
        originalQuestion: null,
      },
      {
        uuid: 'assistant-1',
        role: 'assistant',
        content: 'You can request a refund.',
        user_uuid: null,
        parent_message_uuid: null,
        model_name: 'gpt-test',
        prompt_tokens: 1,
        completion_tokens: 2,
        latency_ms: null,
        finish_reason: 'stop',
        citations: [citation],
        created_at: '2026-07-18T00:00:00Z',
        clientId: 'client-assistant',
        persisted: true,
        streamStatus: 'completed',
        streamError: null,
        originalQuestion: 'How do I request a refund?',
      },
    )

    const wrapper = mount(ChatWorkbenchView, { attachTo: document.body })
    await vi.dynamicImportSettled()

    expect(store.loadSessions).toHaveBeenCalled()
    expect(wrapper.get('[aria-label="新建会话"]').attributes('disabled')).toBeUndefined()
    expect(wrapper.get('textarea[aria-label="消息"]').attributes('maxlength')).toBe('500')
    expect(wrapper.text()).toContain('<img src=x onerror=alert(1)>')
    expect(wrapper.find('img').exists()).toBe(false)

    await wrapper.get('textarea[aria-label="消息"]').setValue('How do I request a refund?')
    await wrapper.get('[aria-label="发送消息"]').trigger('click')
    expect(store.sendQuestion).toHaveBeenCalledWith('How do I request a refund?')

    store.streamStatus = 'streaming'
    await wrapper.vm.$nextTick()
    expect(wrapper.get('[aria-live="polite"]').text()).toContain('助手正在回答')
    await wrapper.get('[aria-label="停止回答"]').trigger('click')
    expect(store.stopStream).toHaveBeenCalled()

    await wrapper.get('[aria-label="来源 C1"]').trigger('click')
    expect(wrapper.get('[data-testid="citation-panel"]').attributes('aria-labelledby')).toBe('citation-title')
    expect(wrapper.text()).toContain('refund-policy.txt')

    await wrapper.get('form.feedback button[type="submit"]').trigger('submit')
    expect(store.submitFeedback).toHaveBeenCalledWith('assistant-1', expect.objectContaining({ rating: 5 }))

    await wrapper.get('[aria-label="退出登录"]').trigger('click')
    expect(auth.logout).toHaveBeenCalled()
    expect(routerReplace).toHaveBeenCalledWith('/login')

    wrapper.unmount()
    expect(store.dispose).toHaveBeenCalled()
  })
})
