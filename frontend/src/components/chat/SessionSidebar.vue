<script setup lang="ts">
import { Plus, MessageSquare, Trash2 } from 'lucide-vue-next'
import SkeletonLoader from '@/components/shared/SkeletonLoader.vue'
import EmptyState from '@/components/shared/EmptyState.vue'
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
        class="icon-button"
        aria-label="新建会话"
        title="新建会话"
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
        title="暂无会话"
        description="点击上方 + 创建你的第一个会话。"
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
        <MessageSquare
          :size="16"
          aria-hidden="true"
        />
        <span class="session-info">
        <span class="session-title">{{ session.title || '未命名会话' }}</span>
        <span class="session-meta">{{ session.message_count }} 条消息</span>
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
  font-size: 1rem;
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
  display: flex;
  align-items: center;
  gap: var(--space-1);
  border-bottom: 1px solid var(--color-border);
  background: transparent;
}

.session-select {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-width: 0;
  flex: 1;
  padding: var(--space-3) var(--space-4);
  border: 0;
  background: transparent;
  color: var(--color-text);
  text-align: left;
  cursor: pointer;
}

.session-row.active {
  box-shadow: inset 3px 0 0 var(--color-action);
  background: #eef8f8;
}

.session-row:hover {
  background: color-mix(in srgb, var(--color-action) 5%, transparent);
}

.session-info {
  display: grid;
  gap: var(--space-1);
  min-width: 0;
  flex: 1;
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

.delete-button {
  display: inline-grid;
  place-items: center;
  margin-right: var(--space-2);
  min-width: 28px;
  min-height: 28px;
  flex-shrink: 0;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--color-text-muted);
  cursor: pointer;
  opacity: 0;
  transition: opacity 120ms, color 120ms, border-color 120ms;
}

.session-row:hover .delete-button {
  opacity: 1;
}

.delete-button:hover {
  color: var(--color-danger);
  border-color: var(--color-border);
}

.skeleton-row {
  display: grid;
  gap: 6px;
  padding: var(--space-3) var(--space-4);
  border-bottom: 1px solid var(--color-border);
}
</style>
