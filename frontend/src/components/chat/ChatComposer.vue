<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowUp, Square } from 'lucide-vue-next'

const props = defineProps<{
  streaming: boolean
}>()

const emit = defineEmits<{ send: [content: string]; stop: [] }>()
const content = ref('')
const trimmed = computed(() => content.value.trim())
const canSend = computed(() => !props.streaming && trimmed.value.length > 0)

function send(): void {
  if (!canSend.value) return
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
  <div class="composer">
    <div class="composer-box">
      <textarea
        id="chat-message"
        v-model="content"
        name="message"
        maxlength="500"
        rows="1"
        placeholder="输入你的问题..."
        aria-label="消息"
        @keydown="onKeydown"
      />
      <button
        v-if="streaming"
        type="button"
        class="stop-btn"
        aria-label="停止"
        @click="$emit('stop')"
      >
        <Square :size="14" aria-hidden="true" />
        停止
      </button>
      <button
        v-else
        type="submit"
        class="send-btn"
        :class="{ active: canSend }"
        :disabled="!canSend"
        aria-label="发送"
        @click="send"
      >
        <ArrowUp :size="16" aria-hidden="true" />
      </button>
    </div>
    <p class="disclaimer">
      内容由 AI 生成，请核对重要信息。
    </p>
  </div>
</template>

<style scoped>
.composer {
  padding: var(--space-3) var(--space-4) var(--space-4);
}

.composer-box {
  max-width: 768px;
  margin: 0 auto;
  display: flex;
  align-items: flex-end;
  gap: var(--space-2);
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: 20px;
  padding: var(--space-2) var(--space-2) var(--space-2) var(--space-4);
  box-shadow: 0 0 8px rgb(15 23 42 / 4%);
  transition: border-color 200ms ease, box-shadow 200ms ease;
}

.composer-box:focus-within {
  border-color: rgba(0, 0, 0, 0.28);
  box-shadow: 0 0 16px rgb(15 23 42 / 10%);
}

textarea {
  flex: 1;
  min-height: 28px;
  max-height: 160px;
  resize: none;
  border: none;
  padding: var(--space-1) 0;
  color: var(--color-text);
  background: transparent;
  font-size: 0.95rem;
  line-height: 1.5;
  outline: none;
  box-shadow: none;
  border-radius: 0;
  align-self: center;
}

textarea:focus-visible {
  outline: none;
  box-shadow: none;
  border-radius: 0;
}

textarea::placeholder {
  color: var(--color-text-muted);
  opacity: 0.5;
}

.stop-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 6px 14px;
  border: 1px solid var(--color-border);
  border-radius: 14px;
  background: var(--color-surface);
  color: var(--color-danger);
  font-size: 0.82rem;
  cursor: pointer;
  flex-shrink: 0;
  transition: background 120ms;
}

.stop-btn:hover {
  background: color-mix(in srgb, var(--color-danger) 8%, transparent);
}

.send-btn {
  display: inline-grid;
  width: 34px;
  height: 34px;
  place-items: center;
  border: none;
  border-radius: 50%;
  background: var(--color-border);
  color: #fff;
  cursor: pointer;
  flex-shrink: 0;
  transition: background 150ms ease, transform 120ms ease;
}

.send-btn.active {
  background: #1a1a1a;
}

.send-btn.active:hover {
  background: #2d2d2d;
}

.send-btn:not(.active) {
  cursor: not-allowed;
}

.disclaimer {
  max-width: 768px;
  margin: var(--space-2) auto 0;
  padding: 0 var(--space-2);
  text-align: center;
  font-size: 0.7rem;
  color: var(--color-text-muted);
  opacity: 0.6;
}
</style>
