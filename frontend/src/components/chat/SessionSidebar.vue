<script setup lang="ts">
import { Plus, MessageSquare, Trash2 } from 'lucide-vue-next'
import SkeletonLoader from '@/components/shared/SkeletonLoader.vue'
import EmptyState from '@/components/shared/EmptyState.vue'
import { formatRelativeTime } from '@/utils/time'
import type { SessionSummary } from '@/types/chat'

defineProps<{
  sessions: SessionSummary[]
  selectedSessionUuid: string | null
  loading: boolean
}>()

const emit = defineEmits<{
  select: [sessionUuid: string]
  create: []
  delete: [sessionUuid: string]
}>()

function onDelete(sessionUuid: string, event: MouseEvent) {
  event.stopPropagation()
  emit('delete', sessionUuid)
}

function formatShortDate(iso: string): string {
  const d = new Date(iso)
  const m = d.getMonth() + 1
  const day = d.getDate()
  const h = d.getHours().toString().padStart(2, '0')
  const min = d.getMinutes().toString().padStart(2, '0')
  return `${m}月${day}日 ${h}:${min}`
}
</script>

<template>
  <aside
    class="session-sidebar"
    aria-label="会话列表"
  >
    <div class="sidebar-head">
      <h2>会话</h2>
      <button
        type="button"
        class="new-session-btn"
        aria-label="新建会话"
        title="新建会话"
        @click="$emit('create')"
      >
        <Plus :size="18" aria-hidden="true" />
      </button>
    </div>

    <div
      v-if="loading"
      class="sidebar-state"
    >
      <div
        v-for="n in 5"
        :key="n"
        class="skeleton-row"
      >
        <SkeletonLoader
          width="75%"
          height="14px"
        />
        <SkeletonLoader
          width="40%"
          height="10px"
        />
      </div>
    </div>
    <div
      v-else-if="sessions.length === 0"
      class="sidebar-state"
    >
      <EmptyState
        :icon="MessageSquare"
        title="暂无会话历史"
        description="发送第一条问题后将自动创建对话"
      />
    </div>
    <div
      v-for="session in sessions"
      v-else
      :key="session.uuid"
      class="session-row"
      :class="{ active: session.uuid === selectedSessionUuid }"
    >
      <button
        type="button"
        class="session-select"
        @click="emit('select', session.uuid)"
      >
        <span class="session-info">
          <span class="session-title">{{ session.title || '未命名会话' }}</span>
          <span class="session-meta">{{ formatShortDate(session.created_at) }}</span>
        </span>
      </button>
      <button
        type="button"
        class="delete-button"
        aria-label="删除会话"
        title="删除会话"
        @click="onDelete(session.uuid, $event)"
      >
        <Trash2 :size="14" aria-hidden="true" />
      </button>
    </div>
  </aside>
</template>

<style scoped>
.session-sidebar {
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--color-surface);
}

.sidebar-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  min-height: 56px;
  padding: 0 var(--space-4);
}

h2 {
  margin: 0;
  font-size: 0.95rem;
  font-weight: 600;
  color: var(--color-text);
}

.new-session-btn {
  display: inline-grid;
  width: 32px;
  height: 32px;
  place-items: center;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--color-text-muted);
  cursor: pointer;
  transition: background 120ms, color 120ms;
}

.new-session-btn:hover {
  background: var(--color-canvas);
  color: var(--color-action);
}

.sidebar-state {
  padding: var(--space-4);
  color: var(--color-text-muted);
}

.session-row {
  display: flex;
  align-items: center;
  gap: var(--space-1);
  margin: 2px var(--space-2);
  border-radius: var(--radius-md);
  background: transparent;
  transition: background 120ms;
}

.session-row.active {
  background: color-mix(in srgb, var(--color-action) 10%, transparent);
}

.session-row:hover {
  background: var(--color-canvas);
}

.session-row.active:hover {
  background: color-mix(in srgb, var(--color-action) 12%, transparent);
}

.session-select {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-width: 0;
  flex: 1;
  padding: var(--space-2) var(--space-3);
  border: 0;
  background: transparent;
  color: var(--color-text);
  text-align: left;
  cursor: pointer;
}

.session-info {
  display: grid;
  gap: 2px;
  min-width: 0;
  flex: 1;
}

.session-title,
.session-meta {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.session-title {
  font-size: 0.875rem;
  font-weight: 500;
}

.session-row.active .session-title {
  color: var(--color-action);
}

.session-meta {
  color: var(--color-text-muted);
  font-size: 0.75rem;
}

.delete-button {
  display: inline-grid;
  place-items: center;
  margin-right: var(--space-1);
  min-width: 28px;
  min-height: 28px;
  flex-shrink: 0;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--color-text-muted);
  cursor: pointer;
  opacity: 0;
  transition: opacity 120ms, color 120ms, background 120ms;
}

.session-row:hover .delete-button {
  opacity: 1;
}

.delete-button:hover {
  color: var(--color-danger);
  background: color-mix(in srgb, var(--color-danger) 10%, transparent);
}

.skeleton-row {
  display: grid;
  gap: 6px;
  padding: var(--space-3) var(--space-4);
}
</style>
