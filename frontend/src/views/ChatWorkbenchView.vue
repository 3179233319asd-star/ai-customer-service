<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { LogOut, Menu, PanelRightClose, X } from 'lucide-vue-next'
import ChatComposer from '@/components/chat/ChatComposer.vue'
import MessageItem from '@/components/chat/MessageItem.vue'
import SessionSidebar from '@/components/chat/SessionSidebar.vue'
import { useAuthStore } from '@/stores/auth'
import { useConversationStore } from '@/stores/conversations'
import type { Citation, CreateFeedbackInput } from '@/types/chat'

const router = useRouter()
const authStore = useAuthStore()
const conversations = useConversationStore()
const selectedCitation = ref<Citation | null>(null)
const sidebarOpen = ref(false)
const citationOpen = ref(false)
const messageList = ref<HTMLElement | null>(null)

const isStreaming = computed(() => ['connecting', 'streaming'].includes(conversations.streamStatus))
const liveText = computed(() => {
  if (isStreaming.value) return 'Assistant is responding'
  if (conversations.streamStatus === 'stopped') return 'Response stopped'
  if (conversations.streamStatus === 'interrupted') return 'Response interrupted'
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
  await conversations.createNewSession('New conversation')
  sidebarOpen.value = false
}

async function selectSession(sessionUuid: string): Promise<void> {
  await conversations.selectSession(sessionUuid)
  sidebarOpen.value = false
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
      aria-label="Open conversations"
      title="Open conversations"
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
        aria-label="Close conversations"
        title="Close conversations"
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
      />
    </div>

    <section
      class="chat-region"
      aria-label="Chat workbench"
    >
      <header class="chat-header">
        <div>
          <h1>{{ conversations.selectedSession?.title || 'Customer support' }}</h1>
          <p>{{ conversations.selectedSession ? `${conversations.selectedSession.message_count} messages` : 'Ready for a new conversation' }}</p>
        </div>
        <button
          type="button"
          class="icon-button"
          aria-label="Sign out"
          title="Sign out"
          @click="signOut"
        >
          <LogOut
            :size="18"
            aria-hidden="true"
          />
        </button>
      </header>

      <div
        ref="messageList"
        class="message-list"
      >
        <div
          v-if="conversations.loadStatus === 'error'"
          class="empty-state"
        >
          <p>{{ conversations.loadError }}</p>
          <button
            type="button"
            @click="initialize"
          >
            Reload
          </button>
        </div>
        <div
          v-else-if="!conversations.selectedSessionUuid"
          class="empty-state"
        >
          <p>Select or create a conversation.</p>
          <button
            type="button"
            @click="createSession"
          >
            New conversation
          </button>
        </div>
        <div
          v-else-if="conversations.messages.length === 0"
          class="empty-state"
        >
          <p>No messages yet.</p>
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
      >
        {{ liveText }}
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
      aria-label="Open citation panel"
      title="Open citation panel"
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
        aria-label="Close citation panel"
        title="Close citation panel"
        @click="citationOpen = false"
      >
        <X
          :size="18"
          aria-hidden="true"
        />
      </button>
      <h2 id="citation-title">
        {{ selectedCitation?.original_filename || 'Citation' }}
      </h2>
      <div
        v-if="selectedCitation"
        class="citation-body"
      >
        <p><strong>{{ selectedCitation.citation_id }}</strong> Score {{ selectedCitation.score }}</p>
        <p v-if="selectedCitation.section_title">
          {{ selectedCitation.section_title }}
        </p>
        <p v-if="selectedCitation.page_number">
          Page {{ selectedCitation.page_number }}
        </p>
        <dl>
          <dt>Document</dt>
          <dd>{{ selectedCitation.document_uuid }}</dd>
          <dt>Chunk</dt>
          <dd>{{ selectedCitation.chunk_uuid }}</dd>
        </dl>
      </div>
      <p
        v-else
        class="empty-citation"
      >
        Select a source from an assistant response.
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
  background: var(--color-canvas);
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

h1,
h2,
p {
  margin: 0;
}

.chat-header h1 {
  font-size: 1rem;
}

.chat-header p,
.live-status,
.empty-citation {
  color: var(--color-text-muted);
}

.message-list {
  min-height: 0;
  overflow: auto;
  padding: var(--space-6);
}

.live-status {
  min-height: 24px;
  padding: 0 var(--space-4);
  font-size: 0.85rem;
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
  gap: var(--space-4);
  padding: var(--space-4);
  border-left: 1px solid var(--color-border);
  background: var(--color-surface);
  overflow: auto;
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
}
</style>
