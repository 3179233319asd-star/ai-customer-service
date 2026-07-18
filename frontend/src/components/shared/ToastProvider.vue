<script setup lang="ts">
import { useToastStore } from '@/stores/toast'
import { AlertCircle, CheckCircle, Info, X } from 'lucide-vue-next'

const toastStore = useToastStore()

function icon(variant: string) {
  switch (variant) {
    case 'success':
      return CheckCircle
    case 'error':
      return AlertCircle
    default:
      return Info
  }
}
</script>

<template>
  <Teleport to="body">
    <div
      class="toast-container"
      aria-live="polite"
      aria-label="通知"
    >
      <TransitionGroup name="toast">
        <div
          v-for="toast in toastStore.toasts"
          :key="toast.id"
          class="toast-item"
          :class="toast.variant"
          role="status"
        >
          <component
            :is="icon(toast.variant)"
            :size="18"
            class="toast-icon"
            aria-hidden="true"
          />
          <span class="toast-message">{{ toast.message }}</span>
          <button
            type="button"
            class="toast-dismiss"
            aria-label="关闭通知"
            @click="toastStore.remove(toast.id)"
          >
            <X :size="14" aria-hidden="true" />
          </button>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<style scoped>
.toast-container {
  position: fixed;
  top: 16px;
  right: 16px;
  z-index: 1000;
  display: grid;
  gap: 8px;
  pointer-events: none;
  max-width: min(420px, calc(100vw - 32px));
}

.toast-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 14px;
  border-radius: var(--radius-md);
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  box-shadow: 0 4px 16px rgb(15 23 42 / 10%);
  pointer-events: auto;
  font-size: 0.9rem;
}

.toast-item.success {
  border-left: 4px solid var(--color-success);
}

.toast-item.error {
  border-left: 4px solid var(--color-danger);
}

.toast-item.info {
  border-left: 4px solid var(--color-action);
}

.toast-icon {
  flex-shrink: 0;
  margin-top: 1px;
}

.toast-item.success .toast-icon {
  color: var(--color-success);
}

.toast-item.error .toast-icon {
  color: var(--color-danger);
}

.toast-item.info .toast-icon {
  color: var(--color-action);
}

.toast-message {
  flex: 1;
  min-width: 0;
  color: var(--color-text);
  line-height: 1.45;
}

.toast-dismiss {
  flex-shrink: 0;
  display: inline-grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--color-text-muted);
  cursor: pointer;
}

.toast-dismiss:hover {
  background: var(--color-canvas);
}

/* TransitionGroup animations */
.toast-enter-active {
  animation: slide-down 280ms ease-out both;
}

.toast-leave-active {
  animation: fade-out 200ms ease-in both;
}
</style>
