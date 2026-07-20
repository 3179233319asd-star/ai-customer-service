<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { LogOut, Menu, Shield, X, AlertCircle, MessageSquare } from 'lucide-vue-next'
import ChatComposer from '@/components/chat/ChatComposer.vue'
import MessageItem from '@/components/chat/MessageItem.vue'
import SessionSidebar from '@/components/chat/SessionSidebar.vue'
import EmptyState from '@/components/shared/EmptyState.vue'
import { useAuthStore } from '@/stores/auth'
import { useConversationStore } from '@/stores/conversations'
import { useToastStore } from '@/stores/toast'
import type { CreateFeedbackInput } from '@/types/chat'

const router = useRouter()
const authStore = useAuthStore()
const conversations = useConversationStore()
const { scrollTick } = storeToRefs(conversations)
const toastStore = useToastStore()
const sidebarOpen = ref(false)
const messageList = ref<HTMLElement | null>(null)

const isStreaming = computed(() => ['connecting', 'streaming'].includes(conversations.streamStatus))
const liveText = computed(() => {
  if (isStreaming.value) return '助手正在回答'
  if (conversations.streamStatus === 'stopped') return '回答已停止'
  if (conversations.streamStatus === 'interrupted') return '回答已中断'
  return ''
})

function scrollToBottom(): void {
  const el = messageList.value
  if (!el) return
  el.scrollTop = el.scrollHeight
}

async function initialize(): Promise<void> {
  await conversations.loadSessions()
  if (!conversations.selectedSessionUuid && conversations.sessions[0]) {
    await conversations.selectSession(conversations.sessions[0].uuid)
  }
  await nextTick()
  scrollToBottom()
}

async function signOut(): Promise<void> {
  conversations.reset()
  await authStore.logout()
  await router.replace('/login')
}

async function createSession(): Promise<void> {
  await conversations.createNewSession(null)
  sidebarOpen.value = false
  toastStore.success('会话已创建')
}

async function selectSession(sessionUuid: string): Promise<void> {
  await conversations.selectSession(sessionUuid)
  sidebarOpen.value = false
  await nextTick()
  scrollToBottom()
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
  if (!conversations.selectedSessionUuid) {
    await conversations.createNewSession()
  }
  void conversations.sendQuestion(content)
}

async function submitFeedback(messageUuid: string, input: CreateFeedbackInput): Promise<void> {
  await conversations.submitFeedback(messageUuid, input)
  toastStore.success('感谢你的反馈！')
}

// Auto-scroll on streaming deltas and new messages
watch(scrollTick, async () => {
  await nextTick()
  scrollToBottom()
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
    @keydown.esc="sidebarOpen = false"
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
      <div class="sidebar-footer">
        <button
          v-if="authStore.user?.role === 'admin'"
          type="button"
          class="footer-action"
          @click="router.push('/admin')"
        >
          <Shield
            :size="16"
            aria-hidden="true"
          />
          管理后台
        </button>
        <button
          type="button"
          class="footer-action logout"
          @click="signOut"
        >
          <LogOut
            :size="16"
            aria-hidden="true"
          />
          退出登录
        </button>
      </div>
    </div>

    <section
      class="chat-region"
      aria-label="聊天工作台"
    >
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
            description="选择左侧会话开始提问。"
          />
        </div>
        <div
          v-else-if="conversations.messages.length === 0"
          class="empty-state"
        >
          <div class="welcome-brand">
            <div class="brand-mark">AI</div>
            <h2>智能客服助手</h2>
            <p>在下方输入你的问题，AI 客服将结合知识库为你解答。</p>
          </div>
        </div>
        <MessageItem
          v-for="message in conversations.messages"
          v-else
          :key="message.clientId"
          :message="message"
          :user-name="authStore.user?.full_name ?? null"
          :feedback-submitted="Boolean(conversations.feedbackByMessageUuid[message.uuid])"
          @retry="conversations.retryLastQuestion"
          @feedback="submitFeedback"
          @send="send"
        />
      </div>

      <p
        aria-live="polite"
        class="live-status"
        :class="{ active: Boolean(liveText) }"
      >
        {{ liveText || '' }}
      </p>
      <ChatComposer
        :streaming="isStreaming"
        @send="send"
        @stop="conversations.stopStream"
      />
    </section>
  </main>
</template>

<style scoped>
.workbench {
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr);
  height: 100dvh;
  overflow: hidden;
  background: var(--color-canvas);
}

.sidebar-shell {
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--color-surface);
}

.chat-region {
  display: grid;
  grid-template-rows: minmax(0, 1fr) auto auto;
  min-height: 0;
}

.sidebar-footer {
  display: grid;
  gap: 2px;
  padding: var(--space-3);
  margin-top: auto;
}

.footer-action {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  width: 100%;
  padding: var(--space-2) var(--space-3);
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--color-text);
  font: inherit;
  font-size: 0.85rem;
  cursor: pointer;
  text-align: left;
  transition: background 120ms;
}

.footer-action:hover {
  background: var(--color-canvas);
}

.footer-action.logout {
  color: var(--color-text-muted);
}

.footer-action.logout:hover {
  color: var(--color-danger);
}

h1, h2, p {
  margin: 0;
}

.message-list {
  min-height: 0;
  overflow: auto;
  padding: var(--space-6) clamp(var(--space-4), calc((100% - 880px) / 2), 6vw);
  scroll-behavior: smooth;
}

.live-status {
  min-height: 20px;
  padding: var(--space-1) var(--space-4);
  font-size: 0.8rem;
  display: flex;
  align-items: center;
  color: var(--color-text-muted);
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

.welcome-brand {
  display: grid;
  justify-items: center;
  gap: var(--space-4);
}

.brand-mark {
  width: 56px;
  height: 56px;
  border-radius: 16px;
  background: linear-gradient(135deg, #1a1a1a, #444444);
  color: #fff;
  display: grid;
  place-items: center;
  font-size: 1.25rem;
  font-weight: 700;
  letter-spacing: 1px;
}

.welcome-brand h2 {
  font-size: 1.15rem;
  color: var(--color-text);
}

.welcome-brand p {
  font-size: 0.9rem;
  max-width: 260px;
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

.mobile-tool,
.drawer-close,
.backdrop {
  display: none;
}

@media (max-width: 767px) {
  .workbench {
    grid-template-columns: 1fr;
  }

  .sidebar-shell {
    position: fixed;
    inset: 0 auto 0 0;
    z-index: 20;
    width: min(86vw, 300px);
    transform: translateX(-100%);
    transition: transform 160ms ease;
  }

  .sidebar-shell.open {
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

  .drawer-close {
    top: var(--space-3);
    right: var(--space-3);
  }

  .message-list {
    padding: var(--space-4);
  }
}
</style>
