<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { LogOut, Menu, PanelRightClose, Shield, X, AlertCircle, MessageSquare, Send } from 'lucide-vue-next'
import ChatComposer from '@/components/chat/ChatComposer.vue'
import MessageItem from '@/components/chat/MessageItem.vue'
import SessionSidebar from '@/components/chat/SessionSidebar.vue'
import EmptyState from '@/components/shared/EmptyState.vue'
import { useAuthStore } from '@/stores/auth'
import { useConversationStore } from '@/stores/conversations'
import { useToastStore } from '@/stores/toast'
import type { Citation, CreateFeedbackInput } from '@/types/chat'

const router = useRouter()
const authStore = useAuthStore()
const conversations = useConversationStore()
const toastStore = useToastStore()
const selectedCitation = ref<Citation | null>(null)
const sidebarOpen = ref(false)
const citationOpen = ref(false)
const messageList = ref<HTMLElement | null>(null)

const isStreaming = computed(() => ['connecting', 'streaming'].includes(conversations.streamStatus))
const liveText = computed(() => {
  if (isStreaming.value) return '助手正在回答'
  if (conversations.streamStatus === 'stopped') return '回答已停止'
  if (conversations.streamStatus === 'interrupted') return '回答已中断'
  return ''
})

function scrollToBottom(scroller: HTMLElement): void {
  if (typeof scroller.scrollTo === 'function') {
    scroller.scrollTo({ top: scroller.scrollHeight })
    return
  }
  scroller.scrollTop = scroller.scrollHeight
}

async function initialize(): Promise<void> {
  await conversations.loadSessions()
  if (!conversations.selectedSessionUuid && conversations.sessions[0]) {
    await conversations.selectSession(conversations.sessions[0].uuid)
  }
}

async function signOut(): Promise<void> {
  conversations.dispose()
  await authStore.logout()
  await router.replace('/login')
}

async function createSession(): Promise<void> {
  await conversations.createNewSession('新建会话')
  sidebarOpen.value = false
  toastStore.success('会话已创建')
}

async function selectSession(sessionUuid: string): Promise<void> {
  await conversations.selectSession(sessionUuid)
  sidebarOpen.value = false
}

async function handleDeleteSession(sessionUuid: string): Promise<void> {
  try {
    await conversations.deleteSession(sessionUuid)
    toastStore.success('会话已删除')
  } catch {
    toastStore.error('删除会话失败，请重试。')
  }
}

async function send(content: string): Promise<void> {
  const scroller = messageList.value
  const shouldStick = !scroller || scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 80
  void conversations.sendQuestion(content)
  await nextTick()
  if (shouldStick) {
    if (scroller) {
      scrollToBottom(scroller)
    }
  }
}

function showCitation(citation: Citation): void {
  selectedCitation.value = citation
  citationOpen.value = true
}

async function submitFeedback(messageUuid: string, input: CreateFeedbackInput): Promise<void> {
  await conversations.submitFeedback(messageUuid, input)
  toastStore.success('感谢你的反馈！')
}

watch(() => conversations.messages.length, async () => {
  await nextTick()
  const scroller = messageList.value
  if (scroller && scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 120) {
    scrollToBottom(scroller)
  }
})

onMounted(() => {
  void initialize()
})

onBeforeUnmount(() => {
  conversations.dispose()
})
</script>

<template>
  <main
    class="workbench"
    @keydown.esc="sidebarOpen = false; citationOpen = false"
  >
    <button
      class="mobile-tool left"
      type="button"
      aria-label="打开会话列表"
      title="打开会话列表"
      @click="sidebarOpen = true"
    >
      <Menu
        :size="18"
        aria-hidden="true"
      />
    </button>

    <div
      v-if="sidebarOpen"
      class="backdrop"
      @click="sidebarOpen = false"
    />
    <div
      class="sidebar-shell"
      :class="{ open: sidebarOpen }"
    >
      <button
        class="drawer-close"
        type="button"
        aria-label="关闭会话列表"
        title="关闭会话列表"
        @click="sidebarOpen = false"
      >
        <X
          :size="18"
          aria-hidden="true"
        />
      </button>
      <SessionSidebar
        :sessions="conversations.sessions"
        :selected-session-uuid="conversations.selectedSessionUuid"
        :loading="conversations.loadStatus === 'loading' && conversations.sessions.length === 0"
        @select="selectSession"
        @create="createSession"
        @delete="handleDeleteSession"
      />
    </div>

    <section
      class="chat-region"
      aria-label="聊天工作台"
    >
      <header class="chat-header">
        <div class="header-copy">
          <span class="eyebrow">AI 客服工作台</span>
          <h1>{{ conversations.selectedSession?.title || '智能客服' }}</h1>
          <p>{{ conversations.selectedSession ? `${conversations.selectedSession.message_count} 条消息 · 引用知识库回答` : '已准备好开始新会话' }}</p>
        </div>
        <div class="header-actions">
          <button
            v-if="authStore.user?.role === 'admin'"
            type="button"
            class="icon-button"
            aria-label="管理后台"
            title="管理后台"
            @click="router.push('/admin')"
          >
            <Shield
              :size="18"
              aria-hidden="true"
            />
          </button>
          <button
            type="button"
            class="icon-button"
            aria-label="退出登录"
            title="退出登录"
            @click="signOut"
          >
            <LogOut
              :size="18"
              aria-hidden="true"
            />
          </button>
        </div>
      </header>

      <div
        ref="messageList"
        class="message-list"
      >
        <div
          v-if="conversations.loadStatus === 'error'"
          class="empty-state"
        >
          <EmptyState
            :icon="AlertCircle"
            title="加载失败"
            :description="conversations.loadError ?? '会话数据加载出错。'"
            variant="error"
          >
            <template #action>
              <button
                type="button"
                @click="initialize"
              >
                重新加载
              </button>
            </template>
          </EmptyState>
        </div>
        <div
          v-else-if="!conversations.selectedSessionUuid"
          class="empty-state"
        >
          <EmptyState
            :icon="MessageSquare"
            title="开始对话"
            description="选择左侧会话，或新建一个开始提问。"
          >
            <template #action>
              <button
                type="button"
                @click="createSession"
              >
                新建会话
              </button>
            </template>
          </EmptyState>
        </div>
        <div
          v-else-if="conversations.messages.length === 0"
          class="empty-state"
        >
          <EmptyState
            :icon="Send"
            title="暂无消息"
            description="在下方输入你的问题，AI 客服将为你解答。"
          />
        </div>
        <MessageItem
          v-for="message in conversations.messages"
          v-else
          :key="message.clientId"
          :message="message"
          :feedback-submitted="Boolean(conversations.feedbackByMessageUuid[message.uuid])"
          @citation="showCitation"
          @retry="conversations.retryLastQuestion"
          @feedback="submitFeedback"
        />
      </div>

      <p
        aria-live="polite"
        class="live-status"
        :class="{ active: Boolean(liveText) }"
      >
        {{ liveText || '输入问题后，助手会基于已上传知识文档回答。' }}
      </p>
      <ChatComposer
        :streaming="isStreaming"
        :disabled="!conversations.selectedSessionUuid"
        @send="send"
        @stop="conversations.stopStream"
      />
    </section>

    <button
      class="mobile-tool right"
      type="button"
      aria-label="打开引用面板"
      title="打开引用面板"
      @click="citationOpen = true"
    >
      <PanelRightClose
        :size="18"
        aria-hidden="true"
      />
    </button>
    <div
      v-if="citationOpen"
      class="backdrop"
      @click="citationOpen = false"
    />
    <aside
      class="citation-panel"
      :class="{ open: citationOpen }"
      data-testid="citation-panel"
      aria-labelledby="citation-title"
    >
      <button
        class="drawer-close"
        type="button"
        aria-label="关闭引用面板"
        title="关闭引用面板"
        @click="citationOpen = false"
      >
        <X
          :size="18"
          aria-hidden="true"
        />
      </button>
      <h2 id="citation-title">
        {{ selectedCitation?.original_filename || '引用详情' }}
      </h2>
      <p class="citation-subtitle">
        助手回答中的来源会显示在这里，便于核对证据链。
      </p>
      <div
        v-if="selectedCitation"
        class="citation-body"
      >
        <p><strong>{{ selectedCitation.citation_id }}</strong> 得分 {{ selectedCitation.score }}</p>
        <p v-if="selectedCitation.section_title">
          {{ selectedCitation.section_title }}
        </p>
        <p v-if="selectedCitation.page_number">
          第 {{ selectedCitation.page_number }} 页
        </p>
        <dl>
          <dt>文档</dt>
          <dd>{{ selectedCitation.document_uuid }}</dd>
          <dt>片段</dt>
          <dd>{{ selectedCitation.chunk_uuid }}</dd>
        </dl>
      </div>
      <p
        v-else
        class="empty-citation"
      >
        请从助手回答中选择一个来源。
      </p>
    </aside>
  </main>
</template>

<style scoped>
.workbench {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr) 360px;
  height: 100dvh;
  overflow: hidden;
  background:
    linear-gradient(180deg, rgb(8 126 139 / 5%), transparent 160px),
    var(--color-canvas);
}

.sidebar-shell,
.citation-panel,
.chat-region {
  min-height: 0;
}

.chat-region {
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto auto;
}

.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  min-height: 64px;
  padding: 0 var(--space-4);
  border-bottom: 1px solid var(--color-border);
  background: var(--color-surface);
}

.header-copy {
  display: grid;
  gap: 2px;
  min-width: 0;
}

.eyebrow {
  color: var(--color-action);
  font-size: 0.72rem;
  font-weight: 800;
}

h1,
h2,
p {
  margin: 0;
}

.chat-header h1 {
  font-size: 1rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.chat-header p,
.live-status,
.empty-citation {
  color: var(--color-text-muted);
}

.message-list {
  min-height: 0;
  overflow: auto;
  padding: var(--space-6) max(var(--space-6), calc((100% - 860px) / 2));
}

.live-status {
  min-height: 24px;
  padding: var(--space-1) var(--space-4);
  border-top: 1px solid color-mix(in srgb, var(--color-border) 55%, transparent);
  font-size: 0.85rem;
}

.live-status.active {
  color: var(--color-action);
}

.empty-state {
  display: grid;
  min-height: 100%;
  place-content: center;
  gap: var(--space-3);
  color: var(--color-text-muted);
  text-align: center;
}

.icon-button,
.mobile-tool,
.drawer-close,
.empty-state button {
  display: inline-grid;
  min-width: 36px;
  min-height: 36px;
  place-items: center;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-text);
}

.citation-panel {
  display: grid;
  align-content: start;
  gap: var(--space-3);
  padding: var(--space-4);
  border-left: 1px solid var(--color-border);
  background: var(--color-surface);
  overflow: auto;
}

.citation-panel h2 {
  font-size: 1rem;
  overflow-wrap: anywhere;
}

.citation-subtitle {
  color: var(--color-text-muted);
  font-size: 0.84rem;
  line-height: 1.55;
}

.citation-body,
dl {
  display: grid;
  gap: var(--space-2);
}

dd {
  margin: 0;
  overflow-wrap: anywhere;
}

.mobile-tool,
.drawer-close,
.backdrop {
  display: none;
}

@media (max-width: 767px) {
  .workbench {
    grid-template-columns: 1fr;
  }

  .sidebar-shell,
  .citation-panel {
    position: fixed;
    inset: 0 auto 0 0;
    z-index: 20;
    width: min(86vw, 320px);
    transform: translateX(-100%);
    transition: transform 160ms ease;
  }

  .citation-panel {
    inset: 0 0 0 auto;
    width: min(88vw, 360px);
    transform: translateX(100%);
  }

  .sidebar-shell.open,
  .citation-panel.open {
    transform: translateX(0);
  }

  .backdrop {
    position: fixed;
    inset: 0;
    z-index: 10;
    display: block;
    background: rgb(15 23 42 / 42%);
  }

  .mobile-tool,
  .drawer-close {
    position: fixed;
    z-index: 30;
    display: inline-grid;
  }

  .mobile-tool.left {
    top: var(--space-3);
    left: var(--space-3);
  }

  .mobile-tool.right {
    right: var(--space-3);
    bottom: 116px;
  }

  .drawer-close {
    top: var(--space-3);
    right: var(--space-3);
  }

  .chat-header {
    padding-left: 60px;
  }

  .message-list {
    padding: var(--space-4);
  }

  .header-copy p {
    display: none;
  }
}
</style>
