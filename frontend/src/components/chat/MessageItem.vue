<script setup lang="ts">
import { ref } from 'vue'
import { FileText, RotateCcw, ChevronDown, ChevronUp } from 'lucide-vue-next'
import FeedbackControl from '@/components/chat/FeedbackControl.vue'
import type { Citation, CreateFeedbackInput } from '@/types/chat'
import type { UiMessage } from '@/stores/conversations'

defineProps<{
  message: UiMessage
  feedbackSubmitted: boolean
}>()

defineEmits<{
  retry: [question: string]
  feedback: [messageUuid: string, input: CreateFeedbackInput]
}>()

const expandedCitation = ref<string | null>(null)

function toggleCitation(citationId: string): void {
  expandedCitation.value = expandedCitation.value === citationId ? null : citationId
}

function formatScore(score: number): string {
  return (score * 100).toFixed(0) + '%'
}
</script>

<template>
  <article
    class="message"
    :class="message.role"
  >
    <div class="message-head">
      <span class="role-mark">{{ message.role === 'user' ? '你' : 'A' }}</span>
      <strong>{{ message.role === 'user' ? '你' : '助手' }}</strong>
      <span v-if="message.streamStatus === 'connecting'" class="stream-pill">正在连接</span>
      <span v-else-if="message.streamStatus === 'streaming'" class="stream-pill active">正在回答</span>
      <span v-else-if="message.streamStatus === 'stopped'" class="stream-pill">已停止</span>
      <span v-else-if="message.streamStatus === 'interrupted'" class="stream-pill danger">已中断</span>
    </div>
    <div class="message-bubble">
      <p class="message-text">
        {{ message.content || (message.role === 'assistant' ? '...' : '') }}
      </p>
    </div>
    <p
      v-if="message.streamError"
      class="message-error"
    >
      {{ message.streamError }}
    </p>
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
          <FileText :size="14" aria-hidden="true" />
          {{ citation.citation_id }}
          <span class="citation-source">· {{ citation.original_filename }}</span>
          <component
            :is="expandedCitation === citation.citation_id ? ChevronUp : ChevronDown"
            :size="12"
            class="chevron"
          />
        </button>
        <div
          v-if="expandedCitation === citation.citation_id"
          class="citation-detail"
        >
          <p class="detail-score">相关度 {{ formatScore(citation.score) }}</p>
          <p v-if="citation.section_title" class="detail-section">章节：{{ citation.section_title }}</p>
          <p v-if="citation.page_number" class="detail-page">第 {{ citation.page_number }} 页</p>
        </div>
      </div>
    </div>
    <button
      v-if="(message.streamStatus === 'interrupted' || message.streamStatus === 'stopped') && message.originalQuestion"
      type="button"
      class="retry-button"
      @click="$emit('retry', message.originalQuestion)"
    >
      <RotateCcw
        :size="15"
        aria-hidden="true"
      />
      重试
    </button>
    <FeedbackControl
      v-if="message.role === 'assistant'"
      :disabled="!message.persisted || message.streamStatus !== 'completed'"
      :submitted="feedbackSubmitted"
      @submit="$emit('feedback', message.uuid, $event)"
    />
  </article>
</template>

<style scoped>
.message {
  max-width: min(760px, 100%);
  padding: var(--space-3) 0;
}

.message.user {
  margin-left: auto;
}

.message-head {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin-bottom: var(--space-2);
  color: var(--color-text-muted);
  font-size: 0.82rem;
}

.message.user .message-head,
.message.user .citations,
.message.user .retry-button {
  justify-content: flex-end;
}

.role-mark {
  display: inline-grid;
  width: 28px;
  height: 28px;
  place-items: center;
  border: 1px solid var(--color-border);
  border-radius: 50%;
  background: var(--color-surface);
  color: var(--color-action);
  font-size: 0.76rem;
  font-weight: 800;
}

.stream-pill {
  padding: 2px 8px;
  border-radius: var(--radius-sm);
  background: var(--color-canvas);
  color: var(--color-text-muted);
  font-size: 0.75rem;
}

.stream-pill.active {
  background: color-mix(in srgb, var(--color-action) 12%, transparent);
  color: var(--color-action);
}

.stream-pill.danger {
  background: color-mix(in srgb, var(--color-danger) 10%, transparent);
  color: var(--color-danger);
}

.message-bubble {
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  padding: var(--space-3) var(--space-4);
}

.message-text {
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  line-height: 1.6;
}

.message.user .message-bubble {
  border-color: color-mix(in srgb, var(--color-action) 22%, var(--color-border));
  background: #e9f6f2;
  text-align: right;
}

.message.assistant .message-bubble {
  box-shadow: 0 1px 0 rgb(15 23 42 / 4%);
}

.message-error {
  color: var(--color-danger);
  margin: var(--space-1) 0 0;
}

/* Citations — inline expandable */
.citations {
  display: grid;
  gap: var(--space-1);
  margin-top: var(--space-3);
}

.citation-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-canvas);
  color: var(--color-action);
  font-size: 0.82rem;
  font-weight: 600;
  padding: 4px 10px;
  cursor: pointer;
}

.citation-chip:hover,
.citation-chip.active {
  background: color-mix(in srgb, var(--color-action) 10%, var(--color-canvas));
}

.citation-source {
  color: var(--color-text-muted);
  font-weight: 400;
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chevron {
  color: var(--color-text-muted);
  flex-shrink: 0;
}

.citation-detail {
  padding: var(--space-2) var(--space-3);
  margin-top: 4px;
  border-left: 2px solid var(--color-action);
  background: color-mix(in srgb, var(--color-action) 4%, transparent);
  border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
  font-size: 0.82rem;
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

.retry-button {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  margin-top: var(--space-3);
  min-height: 32px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-text);
  font-size: 0.82rem;
  cursor: pointer;
}
</style>
