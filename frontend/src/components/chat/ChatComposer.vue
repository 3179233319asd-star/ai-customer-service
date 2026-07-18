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
const composerHint = computed(() => {
  if (props.disabled) return '请选择或新建会话后再发送问题。'
  if (props.streaming) return '助手正在回答，可随时停止。'
  return 'Enter 发送，Shift + Enter 换行。'
})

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
    <div class="composer-head">
      <label for="chat-message">提问</label>
      <span>{{ composerHint }}</span>
    </div>
    <div class="composer-box">
      <textarea
        id="chat-message"
        v-model="content"
        name="message"
        maxlength="500"
        rows="3"
        placeholder="输入客户问题，助手会结合知识库内容回答..."
        :disabled="disabled"
        aria-label="消息"
        @keydown="onKeydown"
      />
      <div class="composer-actions">
        <span class="count">{{ content.length }}/500</span>
        <button
          v-if="streaming"
          type="button"
          class="icon-button danger"
          aria-label="停止回答"
          title="停止回答"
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
          aria-label="发送消息"
          title="发送消息"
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

.composer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
}

label {
  font-weight: 700;
  font-size: 0.9rem;
}

.composer-head span {
  color: var(--color-text-muted);
  font-size: 0.8rem;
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
  background: color-mix(in srgb, var(--color-canvas) 55%, white);
}

.composer-actions {
  display: grid;
  gap: var(--space-2);
  justify-items: center;
}

.count {
  min-width: 48px;
  color: var(--color-text-muted);
  font-size: 0.78rem;
  text-align: center;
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

@media (max-width: 560px) {
  .composer-head {
    align-items: flex-start;
    flex-direction: column;
    gap: 2px;
  }

  .composer-box {
    grid-template-columns: 1fr;
  }

  .composer-actions {
    grid-template-columns: 1fr auto;
    justify-items: end;
  }
}
</style>
