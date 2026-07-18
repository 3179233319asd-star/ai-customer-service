<script setup lang="ts">
import { Plus } from 'lucide-vue-next'
import type { SessionSummary } from '@/types/chat'

defineProps<{
  sessions: SessionSummary[]
  selectedSessionUuid: string | null
  loading: boolean
}>()

defineEmits<{ select: [sessionUuid: string]; create: [] }>()
</script>

<template>
  <aside
    class="session-sidebar"
    aria-label="Conversations"
  >
    <div class="sidebar-head">
      <h2>Conversations</h2>
      <button
        type="button"
        class="icon-button"
        aria-label="New conversation"
        title="New conversation"
        @click="$emit('create')"
      >
        <Plus
          :size="18"
          aria-hidden="true"
        />
      </button>
    </div>

    <div
      v-if="loading"
      class="sidebar-state"
    >
      Loading conversations...
    </div>
    <div
      v-else-if="sessions.length === 0"
      class="sidebar-state"
    >
      No conversations yet.
    </div>
    <button
      v-for="session in sessions"
      v-else
      :key="session.uuid"
      type="button"
      class="session-row"
      :class="{ active: session.uuid === selectedSessionUuid }"
      @click="$emit('select', session.uuid)"
    >
      <span class="session-title">{{ session.title || 'Untitled conversation' }}</span>
      <span class="session-meta">{{ session.message_count }} messages</span>
    </button>
  </aside>
</template>

<style scoped>
.session-sidebar {
  display: flex;
  flex-direction: column;
  min-height: 0;
  border-right: 1px solid var(--color-border);
  background: var(--color-surface);
}

.sidebar-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  min-height: 64px;
  padding: 0 var(--space-4);
  border-bottom: 1px solid var(--color-border);
}

h2 {
  margin: 0;
  font-size: 0.95rem;
}

.icon-button {
  display: inline-grid;
  width: 36px;
  height: 36px;
  place-items: center;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-canvas);
  color: var(--color-text);
}

.sidebar-state {
  padding: var(--space-4);
  color: var(--color-text-muted);
}

.session-row {
  display: grid;
  gap: var(--space-1);
  width: 100%;
  padding: var(--space-3) var(--space-4);
  border: 0;
  border-bottom: 1px solid var(--color-border);
  background: transparent;
  color: var(--color-text);
  text-align: left;
}

.session-row.active {
  box-shadow: inset 3px 0 0 var(--color-action);
  background: #eef8f8;
}

.session-title,
.session-meta {
  min-width: 0;
  overflow-wrap: anywhere;
}

.session-title {
  font-weight: 650;
}

.session-meta {
  color: var(--color-text-muted);
  font-size: 0.82rem;
}
</style>
