<script setup lang="ts">
import { FileText, RotateCcw } from 'lucide-vue-next'
import FeedbackControl from '@/components/chat/FeedbackControl.vue'
import type { Citation, CreateFeedbackInput } from '@/types/chat'
import type { UiMessage } from '@/stores/conversations'

defineProps<{
  message: UiMessage
  feedbackSubmitted: boolean
}>()

defineEmits<{
  citation: [citation: Citation]
  retry: [question: string]
  feedback: [messageUuid: string, input: CreateFeedbackInput]
}>()
</script>

<template>
  <article
    class="message"
    :class="message.role"
  >
    <div class="message-head">
      <strong>{{ message.role === 'user' ? 'You' : 'Assistant' }}</strong>
      <span v-if="message.streamStatus === 'connecting'">Connecting</span>
      <span v-else-if="message.streamStatus === 'streaming'">Streaming</span>
      <span v-else-if="message.streamStatus === 'stopped'">Stopped</span>
      <span v-else-if="message.streamStatus === 'interrupted'">Interrupted</span>
    </div>
    <p class="message-text">
      {{ message.content || (message.role === 'assistant' ? '...' : '') }}
    </p>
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
      <button
        v-for="citation in message.citations"
        :key="citation.citation_id"
        type="button"
        class="citation-button"
        :aria-label="`Source ${citation.citation_id}`"
        :title="`Source ${citation.citation_id}`"
        @click="$emit('citation', citation)"
      >
        <FileText
          :size="15"
          aria-hidden="true"
        />
        {{ citation.citation_id }}
      </button>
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
      Retry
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
  padding: var(--space-4) 0;
}

.message.user {
  margin-left: auto;
}

.message-head {
  display: flex;
  gap: var(--space-2);
  align-items: center;
  margin-bottom: var(--space-2);
  color: var(--color-text-muted);
  font-size: 0.82rem;
}

.message-text {
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  line-height: 1.6;
}

.message.user .message-text {
  border-radius: var(--radius-md);
  background: #e9f6f2;
  padding: var(--space-3);
}

.message-error {
  color: var(--color-danger);
}

.citations,
.retry-button {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-top: var(--space-3);
}

.citation-button,
.retry-button {
  align-items: center;
  min-height: 32px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-text);
}

.citation-button {
  display: inline-flex;
  gap: var(--space-1);
}

.retry-button {
  display: inline-flex;
  gap: var(--space-1);
}
</style>
