<script setup lang="ts">
import { computed, ref } from 'vue'
import { Bot, Copy, Check, RotateCcw, ThumbsUp, ThumbsDown, FileText, ChevronDown, ChevronUp } from 'lucide-vue-next'
import FeedbackControl from '@/components/chat/FeedbackControl.vue'
import type { Citation, CreateFeedbackInput } from '@/types/chat'
import type { UiMessage } from '@/stores/conversations'

const props = defineProps<{
  message: UiMessage
  feedbackSubmitted: boolean
  userName: string | null
}>()

const emit = defineEmits<{
  retry: [question: string]
  feedback: [messageUuid: string, input: CreateFeedbackInput]
  send: [question: string]
}>()

const copied = ref(false)
const expandedCitation = ref<string | null>(null)
const showFeedback = ref(false)

const userInitial = computed(() => {
  const name = props.userName?.trim()
  if (name) return name[0]
  return 'U'
})

const displayContent = computed(() => {
  const raw = props.message.content
  if (!raw) return '...'
  // Collapse 2+ consecutive newlines into a single newline
  return raw.replace(/\n{3,}/g, '\n').replace(/\n{2}/g, '\n')
})

async function copyContent(content: string): Promise<void> {
  try {
    await navigator.clipboard.writeText(content)
    copied.value = true
    setTimeout(() => { copied.value = false }, 2000)
  } catch {
    // fallback silently
  }
}

function toggleCitation(citationId: string): void {
  expandedCitation.value = expandedCitation.value === citationId ? null : citationId
}

function formatScore(score: number): string {
  return (score * 100).toFixed(0) + '%'
}

function onFeedback(input: CreateFeedbackInput): void {
  emit('feedback', props.message.uuid, input)
  showFeedback.value = false
}
</script>

<template>
  <article
    class="message"
    :class="message.role"
  >
    <!-- User message -->
    <template v-if="message.role === 'user'">
      <div class="msg-row">
        <div class="avatar user-avatar" :aria-label="userName ?? '用户'">
          <span class="avatar-text">{{ userInitial }}</span>
        </div>
        <div class="msg-body">
          <span class="msg-label">{{ userName || '你' }}</span>
          <p class="message-text">{{ message.content }}</p>
        </div>
      </div>
    </template>

    <!-- Assistant message -->
    <template v-else>
      <div class="msg-row">
        <div class="avatar bot-avatar" aria-label="AI 助手">
          <Bot :size="18" aria-hidden="true" />
        </div>
        <div class="msg-body">
          <span class="msg-label">AI 助手</span>
          <p class="message-text">
            {{ displayContent }}
          </p>

          <!-- Citations -->
          <div
            v-if="message.citations?.length"
            class="citations"
          >
            <div
              v-for="citation in message.citations"
              :key="citation.citation_id"
              class="citation-item"
            >
              <button
                type="button"
                class="citation-chip"
                :class="{ active: expandedCitation === citation.citation_id }"
                @click="toggleCitation(citation.citation_id)"
              >
                <FileText :size="13" aria-hidden="true" />
                {{ citation.citation_id }}
                <span class="citation-source">{{ citation.original_filename }}</span>
                <component
                  :is="expandedCitation === citation.citation_id ? ChevronUp : ChevronDown"
                  :size="12"
                />
              </button>
              <div
                v-if="expandedCitation === citation.citation_id"
                class="citation-detail"
              >
                <p class="detail-score">相关度 {{ formatScore(citation.score) }}</p>
                <p v-if="citation.section_title">章节：{{ citation.section_title }}</p>
                <p v-if="citation.page_number">第 {{ citation.page_number }} 页</p>
              </div>
            </div>
          </div>

          <!-- Suggestions -->
          <div
            v-if="message.suggestions?.length && message.streamStatus === 'completed'"
            class="suggestions"
          >
            <span class="suggestions-label">你可能想问：</span>
            <button
              v-for="(q, idx) in message.suggestions"
              :key="idx"
              type="button"
              class="suggestion-chip"
              @click="$emit('send', q)"
            >
              {{ q }}
            </button>
          </div>

          <!-- Error -->
          <p
            v-if="message.streamError"
            class="message-error"
          >
            {{ message.streamError }}
          </p>

          <!-- Actions bar -->
          <div
            v-if="message.persisted || message.streamStatus === 'completed'"
            class="actions"
          >
            <button
              type="button"
              class="action-btn"
              title="复制"
              @click="copyContent(message.content)"
            >
              <Check v-if="copied" :size="15" class="icon-copied" />
              <Copy v-else :size="15" />
            </button>

            <button
              v-if="(message.streamStatus === 'interrupted' || message.streamStatus === 'stopped') && message.originalQuestion"
              type="button"
              class="action-btn"
              title="重试"
              @click="$emit('retry', message.originalQuestion)"
            >
              <RotateCcw :size="15" />
            </button>

            <button
              v-if="!feedbackSubmitted"
              type="button"
              class="action-btn"
              title="反馈"
              @click="showFeedback = !showFeedback"
            >
              <ThumbsUp v-if="!showFeedback" :size="15" />
              <ThumbsDown v-else :size="15" />
            </button>

            <span v-if="feedbackSubmitted" class="feedback-done">已评价</span>
          </div>

          <FeedbackControl
            v-if="showFeedback && !feedbackSubmitted"
            :disabled="!message.persisted || message.streamStatus !== 'completed'"
            :submitted="false"
            @submit="onFeedback"
          />
        </div>
      </div>
    </template>
  </article>
</template>

<style scoped>
.message {
  padding: var(--space-4) 0;
}

.message + .message {
  padding-top: 0;
}

/* ── Row layout ── */
.msg-row {
  display: flex;
  gap: var(--space-3);
  max-width: 880px;
  margin: 0 auto;
}

/* ── Avatar ── */
.avatar {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  flex-shrink: 0;
}

.bot-avatar {
  background: linear-gradient(135deg, var(--color-action), color-mix(in srgb, var(--color-action) 60%, #4f46e5));
  color: #fff;
  box-shadow: 0 2px 8px color-mix(in srgb, var(--color-action) 40%, transparent);
}

.user-avatar {
  background: linear-gradient(135deg, #6366f1, #8b5cf6);
  color: #fff;
  box-shadow: 0 2px 8px rgb(99 102 241 / 35%);
}

.avatar-text {
  font-size: 0.95rem;
  font-weight: 700;
  line-height: 1;
  user-select: none;
}

/* ── Message body ── */
.msg-body {
  min-width: 0;
  flex: 1;
}

/* ── Label ── */
.msg-label {
  display: block;
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--color-text);
  margin-bottom: 2px;
}

/* ── Text ── */
.message-text {
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  line-height: 1.7;
  font-size: 0.9375rem;
  color: var(--color-text);
}

/* ── Error ── */
.message-error {
  color: var(--color-danger);
  margin-top: var(--space-2);
  font-size: 0.82rem;
}

/* ── Actions bar ── */
.actions {
  display: flex;
  align-items: center;
  gap: 2px;
  margin-top: var(--space-2);
}

.action-btn {
  display: inline-grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--color-text-muted);
  cursor: pointer;
  transition: color 120ms, background 120ms;
}

.action-btn:hover {
  background: var(--color-surface-muted);
  color: var(--color-text);
}

.icon-copied {
  color: var(--color-success);
}

.feedback-done {
  font-size: 0.78rem;
  color: var(--color-text-muted);
  margin-left: var(--space-1);
}

/* ── Citations ── */
.citations {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1);
  margin-top: var(--space-3);
}

.citation-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-text-muted);
  font-size: 0.78rem;
  padding: 4px 10px;
  cursor: pointer;
  transition: border-color 120ms, color 120ms;
}

.citation-chip:hover,
.citation-chip.active {
  border-color: var(--color-action);
  color: var(--color-action);
}

.citation-source {
  max-width: 140px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  opacity: 0.65;
}

.citation-detail {
  padding: var(--space-2) var(--space-3);
  margin-top: var(--space-1);
  border-left: 2px solid var(--color-action);
  background: var(--color-surface);
  border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
  font-size: 0.78rem;
  color: var(--color-text-muted);
}

.citation-detail p {
  margin: 0;
}

.citation-detail p + p {
  margin-top: 2px;
}

.detail-score {
  color: var(--color-text);
  font-weight: 600;
}

/* ── Suggestions ── */
.suggestions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  margin-top: var(--space-3);
  padding-top: var(--space-2);
  border-top: 1px solid var(--color-border);
}

.suggestions-label {
  font-size: 0.78rem;
  color: var(--color-text-muted);
}

.suggestion-chip {
  border: 1px solid var(--color-border);
  border-radius: 20px;
  background: var(--color-surface);
  color: var(--color-action);
  font-size: 0.82rem;
  padding: 4px 14px;
  cursor: pointer;
  transition: background 120ms, border-color 120ms;
}

.suggestion-chip:hover {
  background: color-mix(in srgb, var(--color-action) 8%, transparent);
  border-color: var(--color-action);
}
</style>
