import { ref } from 'vue'
import { defineStore } from 'pinia'

export type ToastVariant = 'success' | 'error' | 'info'

export interface ToastEntry {
  id: string
  message: string
  variant: ToastVariant
  durationMs: number
}

const DEFAULT_DURATION = 4000

export const useToastStore = defineStore('toast', () => {
  const toasts = ref<ToastEntry[]>([])

  let counter = 0

  function add(message: string, variant: ToastVariant = 'info', durationMs: number = DEFAULT_DURATION): string {
    const id = `toast-${++counter}-${Date.now()}`
    toasts.value = [...toasts.value, { id, message, variant, durationMs }]

    if (durationMs > 0) {
      setTimeout(() => remove(id), durationMs)
    }

    return id
  }

  function remove(id: string): void {
    toasts.value = toasts.value.filter((t) => t.id !== id)
  }

  function success(message: string): string {
    return add(message, 'success')
  }

  function error(message: string): string {
    return add(message, 'error', 6000)
  }

  function info(message: string): string {
    return add(message, 'info')
  }

  return { toasts, add, remove, success, error, info }
})
