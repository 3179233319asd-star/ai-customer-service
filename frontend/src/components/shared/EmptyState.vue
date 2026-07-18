<script setup lang="ts">
import { computed } from 'vue'
import type { Component } from 'vue'

const props = withDefaults(
  defineProps<{
    icon: Component
    title: string
    description?: string
    variant?: 'default' | 'error'
  }>(),
  { description: '', variant: 'default' },
)

const iconSize = computed(() => (props.variant === 'error' ? 40 : 36))
</script>

<template>
  <div
    class="empty-state"
    :class="variant"
  >
    <div class="empty-icon">
      <component
        :is="icon"
        :size="iconSize"
        aria-hidden="true"
      />
    </div>
    <p class="empty-title">
      {{ title }}
    </p>
    <p
      v-if="description"
      class="empty-desc"
    >
      {{ description }}
    </p>
    <div
      v-if="$slots.action"
      class="empty-action"
    >
      <slot name="action" />
    </div>
  </div>
</template>

<style scoped>
.empty-state {
  display: grid;
  place-items: center;
  gap: var(--space-3);
  padding: var(--space-8);
  text-align: center;
}

.empty-icon {
  color: var(--color-text-muted);
  animation: bounce-gentle 2.6s ease-in-out infinite;
}

.empty-state.error .empty-icon {
  color: var(--color-danger);
  animation: none;
}

.empty-title {
  margin: 0;
  font-size: 0.95rem;
  font-weight: 600;
  color: var(--color-text);
}

.empty-desc {
  margin: 0;
  font-size: 0.85rem;
  color: var(--color-text-muted);
  max-width: 320px;
}

.empty-action {
  margin-top: var(--space-1);
}
</style>
