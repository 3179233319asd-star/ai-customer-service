<script setup lang="ts">
import { computed, ref } from 'vue'
import { Send, Square } from 'lucide-vue-next'

const props = defineProps<{
  streaming: boolean
  disabled: boolean
}>()

const emit = defineEmits<{ send: [content: string]; stop: [] }>()
const content = ref('')
const trimmed = computed(() => content.value.trim())
const canSend = computed(() => !props.disabled && !props.streaming && trimmed.value.length > 0)

function send(): void {
  if (!canSend.value) {
    return
  }
  emit('send', trimmed.value)
  content.value = ''
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    send()
  }
}
</script>

<template>
  <form
    class="composer"
    @submit.prevent="send"
  >
    <label for="chat-message">Message</label>
    <div class="composer-box">
      <textarea
        id="chat-message"
        v-model="content"
        name="message"
        maxlength="500"
        rows="3"
        :disabled="disabled"
        aria-label="Message"
        @keydown="onKeydown"
      />
      <div class="composer-actions">
        <span class="count">{{ content.length }}/500</span>
        <button
          v-if="streaming"
          type="button"
          class="icon-button danger"
          aria-label="Stop response"
          title="Stop response"
          @click="$emit('stop')"
        >
          <Square
            :size="18"
            aria-hidden="true"
          />
        </button>
        <button
          v-else
          type="submit"
          class="icon-button primary"
          aria-label="Send message"
          title="Send message"
          :disabled="!canSend"
        >
          <Send
            :size="18"
            aria-hidden="true"
          />
        </button>
      </div>
    </div>
  </form>
</template>

<style scoped>
.composer {
  display: grid;
  gap: var(--space-2);
  padding: var(--space-4);
  border-top: 1px solid var(--color-border);
  background: var(--color-surface);
}

label {
  font-weight: 650;
  font-size: 0.9rem;
}

.composer-box {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: var(--space-3);
  align-items: end;
}

textarea {
  min-height: 84px;
  max-height: 180px;
  width: 100%;
  resize: vertical;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  padding: var(--space-3);
  color: var(--color-text);
}

.composer-actions {
  display: grid;
  gap: var(--space-2);
  justify-items: center;
}

.count {
  color: var(--color-text-muted);
  font-size: 0.78rem;
}

.icon-button {
  display: inline-grid;
  width: 42px;
  height: 42px;
  place-items: center;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
}

.primary {
  background: var(--color-action);
  color: white;
}

.danger {
  background: #fff4f4;
  color: var(--color-danger);
}
</style>
