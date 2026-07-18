<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowLeft, BarChart3, BookOpen, MessageSquare, ThumbsUp, Users, AlertCircle,
  FileText, ChevronRight, X,
} from 'lucide-vue-next'
import SkeletonLoader from '@/components/shared/SkeletonLoader.vue'
import EmptyState from '@/components/shared/EmptyState.vue'
import NumberTicker from '@/components/shared/NumberTicker.vue'
import CardSpotlight from '@/components/shared/CardSpotlight.vue'
import KnowledgeManagementView from '@/views/knowledge/KnowledgeManagementView.vue'
import { ApiError } from '@/api/client'
import * as adminApi from '@/api/admin'
import type {
  AdminFeedbackStats,
  AdminSessionDetailPayload,
  AdminSessionSummary,
  AdminUsageStats,
} from '@/types/admin'

const router = useRouter()

const activeTab = ref<'overview' | 'sessions' | 'knowledge'>('overview')

// Usage stats
const usageStats = ref<AdminUsageStats | null>(null)
const usageLoading = ref(false)
const usageError = ref('')

// Feedback stats
const feedbackStats = ref<AdminFeedbackStats | null>(null)
const feedbackLoading = ref(false)

// Session list
const sessions = ref<AdminSessionSummary[]>([])
const sessionsTotal = ref(0)
const sessionsOffset = ref(0)
const sessionsLoading = ref(false)
const sessionsError = ref('')
const PAGE_SIZE = 20

// Session detail
const selectedSession = ref<AdminSessionDetailPayload | null>(null)
const detailLoading = ref(false)

const hasMoreSessions = computed(() => sessionsOffset.value + PAGE_SIZE < sessionsTotal.value)

function formatDate(iso: string | null): string {
  if (!iso) return '-'
  return new Date(iso).toLocaleString('zh-CN')
}

function statusLabel(status: string): string {
  const labels: Record<string, string> = {
    active: '活跃', closed: '已关闭', archived: '已归档',
  }
  return labels[status] ?? status
}

async function loadUsage(): Promise<void> {
  usageLoading.value = true
  usageError.value = ''
  try {
    usageStats.value = await adminApi.getUsageStats()
  } catch (err) {
    usageError.value = err instanceof ApiError ? err.message : '加载用量统计失败'
  } finally {
    usageLoading.value = false
  }
}

async function loadFeedback(): Promise<void> {
  feedbackLoading.value = true
  try {
    feedbackStats.value = await adminApi.getFeedbackStats()
  } catch {
    // 非关键数据，静默处理
  } finally {
    feedbackLoading.value = false
  }
}

async function loadSessions(): Promise<void> {
  sessionsLoading.value = true
  sessionsError.value = ''
  try {
    const data = await adminApi.listSessions(sessionsOffset.value, PAGE_SIZE)
    sessions.value = data.sessions
    sessionsTotal.value = data.total
  } catch (err) {
    sessionsError.value = err instanceof ApiError ? err.message : '加载会话列表失败'
  } finally {
    sessionsLoading.value = false
  }
}

async function goToPage(newOffset: number): Promise<void> {
  sessionsOffset.value = newOffset
  await loadSessions()
}

async function showDetail(uuid: string): Promise<void> {
  detailLoading.value = true
  try {
    selectedSession.value = await adminApi.getSessionDetail(uuid)
  } catch {
    selectedSession.value = null
  } finally {
    detailLoading.value = false
  }
}

function closeDetail(): void {
  selectedSession.value = null
}

onMounted(() => {
  void loadUsage()
  void loadFeedback()
  void loadSessions()
})
</script>

<template>
  <main class="admin-page">
    <header class="page-header">
      <button type="button" class="back-button" @click="router.push('/chat')">
        <ArrowLeft :size="18" aria-hidden="true" />
        返回聊天
      </button>
      <div>
        <h1>管理后台</h1>
        <p>查看用量、反馈、会话记录和知识库状态。</p>
      </div>
    </header>

    <!-- Tab bar -->
    <nav class="tab-bar" aria-label="管理导航">
      <button
        :class="{ active: activeTab === 'overview' }"
        type="button"
        :aria-pressed="activeTab === 'overview'"
        @click="activeTab = 'overview'"
      >
        <BarChart3 :size="16" aria-hidden="true" />
        概览统计
      </button>
      <button
        :class="{ active: activeTab === 'sessions' }"
        type="button"
        :aria-pressed="activeTab === 'sessions'"
        @click="activeTab = 'sessions'"
      >
        <MessageSquare :size="16" aria-hidden="true" />
        全部会话
      </button>
      <button
        :class="{ active: activeTab === 'knowledge' }"
        type="button"
        :aria-pressed="activeTab === 'knowledge'"
        @click="activeTab = 'knowledge'"
      >
        <BookOpen :size="16" aria-hidden="true" />
        知识库
      </button>
    </nav>

    <!-- Overview Tab -->
    <Transition name="tab-fade" mode="out-in">
      <section v-if="activeTab === 'overview'" key="overview" class="overview-tab">
      <h2>用量概览</h2>

      <div v-if="usageLoading" class="loading-state">
        <div class="skeleton-grid">
          <div
            v-for="n in 10"
            :key="n"
            class="skeleton-card"
          >
            <SkeletonLoader
              width="60%"
              height="24px"
            />
            <SkeletonLoader
              width="80%"
              height="12px"
            />
          </div>
        </div>
      </div>

      <div v-else-if="usageError" class="error-state">
        <AlertCircle :size="20" aria-hidden="true" />
        <p>{{ usageError }}</p>
      </div>

      <div v-else-if="usageStats" class="stats-grid">
        <CardSpotlight
          v-for="(card, idx) in [
            { icon: Users, value: usageStats.unique_users, label: '活跃用户' },
            { icon: MessageSquare, value: usageStats.message_count, label: '总消息' },
            { icon: ThumbsUp, value: usageStats.assistant_message_count, label: 'AI 回复' },
            { icon: FileText, value: usageStats.upload_count, label: '文档上传' },
            { value: usageStats.prompt_tokens, label: 'Prompt Token' },
            { value: usageStats.completion_tokens, label: 'Completion Token' },
            { value: usageStats.retrieval_count, label: '检索次数' },
            { value: usageStats.llm_error_count, label: 'LLM 错误', warn: true },
            { value: usageStats.llm_request_count, label: 'LLM 请求' },
            { value: usageStats.embedding_tokens, label: 'Embedding Token' },
          ]"
          :key="card.label"
          :class="{ warn: card.warn }"
          :style="{ animationDelay: `${idx * 50}ms` }"
          class="stat-card stat-card-enter"
        >
          <div class="stat-card-inner">
            <component
              :is="card.icon"
              v-if="card.icon"
              :size="20"
              aria-hidden="true"
            />
            <span class="stat-value">
              <NumberTicker :value="card.value" :decimal-places="0" />
            </span>
            <span class="stat-label">{{ card.label }}</span>
          </div>
        </CardSpotlight>
      </div>

      <h2 class="section-title">反馈统计</h2>

      <div v-if="feedbackLoading" class="loading-state">
        <SkeletonLoader
          width="100%"
          height="60px"
        />
      </div>

      <div v-else-if="feedbackStats" class="feedback-panel">
        <div v-if="feedbackStats.total === 0" class="empty-state">
          <EmptyState
            :icon="ThumbsUp"
            title="暂无反馈数据"
          />
        </div>
        <div v-else class="feedback-summary">
          <span class="fb-total">共 {{ feedbackStats.total }} 条反馈</span>
          <span v-if="feedbackStats.average_rating !== null" class="fb-rating">
            平均评分 {{ feedbackStats.average_rating.toFixed(1) }} / 5
          </span>
        </div>

        <div v-if="Object.keys(feedbackStats.rating_distribution).length" class="fb-section">
          <h3>评分分布</h3>
          <div class="fb-bars">
            <div
              v-for="(count, rating) in feedbackStats.rating_distribution"
              :key="rating"
              class="fb-bar-row"
            >
              <span class="fb-bar-label">{{ rating }} 分</span>
              <div class="fb-bar-track">
                <div
                  class="fb-bar-fill"
                  :style="{ width: feedbackStats.total ? `${(count as number) / feedbackStats.total * 100}%` : '0%' }"
                />
              </div>
              <span class="fb-bar-count">{{ count }}</span>
            </div>
          </div>
        </div>

        <div v-if="Object.keys(feedbackStats.category_counts).length" class="fb-section">
          <h3>分类统计</h3>
          <div class="fb-tags">
            <span
              v-for="(count, category) in feedbackStats.category_counts"
              :key="category"
              class="fb-tag"
            >
              {{ category }}：{{ count }}
            </span>
          </div>
        </div>
      </div>
    </section>
    </Transition>

    <!-- Sessions Tab -->
    <Transition name="tab-fade" mode="out-in">
      <section v-if="activeTab === 'sessions'" key="sessions" class="sessions-tab">
      <div v-if="sessionsLoading" class="loading-state">
        <div
          v-for="n in 6"
          :key="n"
          class="skeleton-row-item"
        >
          <SkeletonLoader
            width="50%"
            height="16px"
          />
          <SkeletonLoader
            width="35%"
            height="12px"
          />
        </div>
      </div>

      <div v-else-if="sessionsError" class="error-state">
        <AlertCircle :size="20" aria-hidden="true" />
        <p>{{ sessionsError }}</p>
      </div>

      <div v-else-if="sessions.length === 0" class="empty-state">
        <EmptyState
          :icon="MessageSquare"
          title="暂无会话记录"
        />
      </div>

      <div v-else class="session-list">
        <div class="list-header">
          <span>{{ sessionsTotal }} 个会话</span>
        </div>
        <article
          v-for="s in sessions"
          :key="s.uuid"
          class="session-row"
          @click="showDetail(s.uuid)"
        >
          <div class="row-main">
            <span class="row-title">{{ s.title || '未命名会话' }}</span>
            <span class="row-meta">
              {{ s.owner.full_name || s.owner.email }}
              &middot;
              {{ s.message_count }} 条消息
              &middot;
              {{ statusLabel(s.status) }}
            </span>
          </div>
          <div class="row-trailing">
            <span class="row-date">{{ formatDate(s.last_message_at) }}</span>
            <ChevronRight :size="16" aria-hidden="true" />
          </div>
        </article>
      </div>

      <div v-if="hasMoreSessions || sessionsOffset > 0" class="pagination">
        <button
          type="button"
          :disabled="sessionsOffset === 0"
          @click="goToPage(Math.max(0, sessionsOffset - PAGE_SIZE))"
        >
          上一页
        </button>
        <span>{{ Math.floor(sessionsOffset / PAGE_SIZE) + 1 }} / {{ Math.ceil(sessionsTotal / PAGE_SIZE) || 1 }}</span>
        <button
          type="button"
          :disabled="!hasMoreSessions"
          @click="goToPage(sessionsOffset + PAGE_SIZE)"
        >
          下一页
        </button>
      </div>
    </section>
    </Transition>

    <!-- Knowledge Tab -->
    <Transition name="tab-fade" mode="out-in">
      <section v-if="activeTab === 'knowledge'" key="knowledge" class="knowledge-tab">
        <KnowledgeManagementView />
      </section>
    </Transition>

    <!-- Session Detail Overlay -->
    <Transition name="overlay">
    <div v-if="selectedSession" class="detail-overlay" @click.self="closeDetail">
      <div class="detail-panel">
        <header class="detail-header">
          <h2>{{ selectedSession.session.title || '会话详情' }}</h2>
          <button type="button" class="close-btn" aria-label="关闭" @click="closeDetail">
            <X :size="18" aria-hidden="true" />
          </button>
        </header>
        <div class="detail-meta">
          <span>用户：{{ selectedSession.session.owner.full_name || selectedSession.session.owner.email }}</span>
          <span>{{ selectedSession.session.message_count }} 条消息</span>
          <span>{{ statusLabel(selectedSession.session.status) }}</span>
        </div>

        <div v-if="detailLoading" class="loading-state">
          <div class="skeleton-msg-list">
            <div
              v-for="n in 4"
              :key="n"
              class="skeleton-msg"
            >
              <SkeletonLoader
                width="30%"
                height="14px"
              />
              <SkeletonLoader
                width="100%"
                height="48px"
              />
            </div>
          </div>
        </div>

        <div v-else class="message-list">
          <div
            v-for="msg in selectedSession.messages"
            :key="msg.uuid"
            class="msg-bubble"
            :class="{ assistant: msg.role === 'assistant' }"
          >
            <div class="msg-head">
              <span class="msg-role">{{ msg.role === 'assistant' ? 'AI' : '用户' }}</span>
              <span v-if="msg.model_name" class="msg-model">{{ msg.model_name }}</span>
              <span v-if="msg.prompt_tokens || msg.completion_tokens" class="msg-tokens">
                {{ msg.prompt_tokens }}+{{ msg.completion_tokens }} tokens
              </span>
            </div>
            <p class="msg-content">{{ msg.content }}</p>
          </div>
        </div>
      </div>
    </div>
    </Transition>
  </main>
</template>

<style scoped>
.admin-page {
  max-width: 1040px;
  margin: 0 auto;
  padding: var(--space-6) var(--space-4);
  min-height: 100dvh;
}

.page-header {
  display: flex;
  align-items: center;
  gap: var(--space-4);
  margin-bottom: var(--space-5, 20px);
}

.page-header h1 { margin: 0; font-size: 1.25rem; }

.page-header p {
  margin: 4px 0 0;
  color: var(--color-text-muted);
  font-size: 0.9rem;
}

.back-button {
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-text);
  padding: var(--space-1) var(--space-3);
  font-size: 0.875rem;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
}
.back-button:hover { background: var(--color-canvas); }

/* Tabs */
.tab-bar {
  display: flex;
  gap: var(--space-2);
  margin-bottom: var(--space-6);
  padding: 4px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
}

.tab-bar button {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  padding: var(--space-2) var(--space-4);
  font: inherit;
  font-size: 0.9rem;
  color: var(--color-text-muted);
  cursor: pointer;
}

.tab-bar button.active {
  color: var(--color-action);
  border-color: color-mix(in srgb, var(--color-action) 18%, var(--color-border));
  background: color-mix(in srgb, var(--color-action) 9%, transparent);
}

/* Stats Grid */
h2 { font-size: 1rem; margin: 0 0 var(--space-3); }

.section-title { margin-top: var(--space-8); }

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
  gap: var(--space-3);
}

.stat-card {
  animation: slide-up 400ms ease-out both;
}

.stat-card.warn {
  border-color: color-mix(in srgb, var(--color-danger) 30%, transparent);
}

.stat-card-inner {
  display: grid;
  gap: 4px;
  padding: var(--space-3) var(--space-4);
  min-height: 104px;
  align-content: center;
}

.stat-value {
  font-size: 1.5rem;
  font-weight: 700;
}

.stat-label {
  font-size: 0.8rem;
  color: var(--color-text-muted);
}

/* Feedback */
.feedback-panel {
  display: grid;
  gap: var(--space-4);
  padding: var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
}

.feedback-summary {
  display: flex;
  gap: var(--space-4);
  font-size: 0.95rem;
}

.fb-rating { color: var(--color-action); font-weight: 600; }

.fb-section h3 { font-size: 0.85rem; margin: 0 0 var(--space-2); }

.fb-bars { display: grid; gap: var(--space-1); }

.fb-bar-row {
  display: grid;
  grid-template-columns: 42px 1fr 32px;
  align-items: center;
  gap: var(--space-2);
}

.fb-bar-label { font-size: 0.8rem; color: var(--color-text-muted); }

.fb-bar-track {
  height: 8px;
  border-radius: 4px;
  background: var(--color-canvas);
  overflow: hidden;
}

.fb-bar-fill {
  height: 100%;
  border-radius: 4px;
  background: var(--color-action);
  transition: width 300ms ease;
}

.fb-bar-count { font-size: 0.8rem; text-align: right; }

.fb-tags { display: flex; flex-wrap: wrap; gap: var(--space-2); }

.fb-tag {
  font-size: 0.8rem;
  padding: 2px var(--space-2);
  border-radius: var(--radius-sm);
  background: var(--color-canvas);
  border: 1px solid var(--color-border);
}

/* Session List */
.session-list { display: grid; gap: var(--space-1); }

.list-header {
  font-size: 0.85rem;
  color: var(--color-text-muted);
  padding: 0 var(--space-2);
  margin-bottom: var(--space-1);
}

.session-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  cursor: pointer;
  box-shadow: 0 1px 0 rgb(15 23 42 / 4%);
  transition: border-color 120ms, transform 120ms;
}

.session-row:hover {
  border-color: var(--color-action);
  transform: translateY(-1px);
}

.row-main { display: grid; gap: 2px; min-width: 0; }

.row-title { font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.row-meta { font-size: 0.8rem; color: var(--color-text-muted); }

.row-trailing {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  flex-shrink: 0;
}

.row-date { font-size: 0.8rem; color: var(--color-text-muted); white-space: nowrap; }

/* Detail Overlay */
.detail-overlay {
  position: fixed;
  inset: 0;
  z-index: 40;
  background: rgb(15 23 42 / 50%);
  display: grid;
  place-items: center;
  padding: var(--space-4);
}

.detail-panel {
  width: min(100%, 720px);
  max-height: 80vh;
  background: var(--color-surface);
  border-radius: var(--radius-md);
  box-shadow: 0 24px 80px rgb(15 23 42 / 22%);
  display: grid;
  grid-template-rows: auto auto minmax(0, 1fr);
  overflow: hidden;
}

.detail-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--space-3) var(--space-4);
  border-bottom: 1px solid var(--color-border);
}

.detail-header h2 { margin: 0; font-size: 1rem; }

.close-btn {
  border: none;
  background: none;
  color: var(--color-text-muted);
  cursor: pointer;
  padding: var(--space-1);
  border-radius: var(--radius-sm);
}
.close-btn:hover { background: var(--color-canvas); }

.detail-meta {
  display: flex;
  gap: var(--space-3);
  padding: var(--space-2) var(--space-4);
  font-size: 0.8rem;
  color: var(--color-text-muted);
  border-bottom: 1px solid var(--color-border);
}

.message-list {
  overflow: auto;
  padding: var(--space-4);
  display: grid;
  gap: var(--space-3);
}

.msg-bubble {
  padding: var(--space-3);
  border-radius: var(--radius-md);
  background: color-mix(in srgb, var(--color-action) 6%, transparent);
}

.msg-bubble.assistant {
  background: var(--color-canvas);
}

.msg-head {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin-bottom: var(--space-1);
}

.msg-role { font-size: 0.8rem; font-weight: 600; }

.msg-model, .msg-tokens {
  font-size: 0.75rem;
  color: var(--color-text-muted);
}

.msg-content {
  margin: 0;
  font-size: 0.9rem;
  line-height: 1.55;
  white-space: pre-wrap;
}

/* Shared states */
.loading-state, .error-state, .empty-state, .empty-text {
  display: grid;
  place-items: center;
  gap: var(--space-2);
  padding: var(--space-8);
  color: var(--color-text-muted);
}

.skeleton-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
  gap: var(--space-3);
  width: 100%;
}

.skeleton-card {
  display: grid;
  gap: 8px;
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
}

.skeleton-row-item {
  display: grid;
  gap: 6px;
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
}

.skeleton-msg-list {
  display: grid;
  gap: var(--space-3);
  width: 100%;
}

.skeleton-msg {
  display: grid;
  gap: 8px;
  padding: var(--space-3);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  border: 1px solid var(--color-border);
}

.error-state { color: var(--color-danger); }

/* Pagination */
.pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-4);
  margin-top: var(--space-6);
}

.pagination button {
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-text);
  padding: var(--space-1) var(--space-3);
  font-size: 0.875rem;
  cursor: pointer;
}

.pagination button:disabled { opacity: 0.4; cursor: not-allowed; }
.pagination span { font-size: 0.875rem; color: var(--color-text-muted); }

/* Utility */
.spin { animation: spin 0.9s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

/* Tab transitions */
.tab-fade-enter-active,
.tab-fade-leave-active {
  transition: opacity 180ms ease;
}

.tab-fade-enter-from,
.tab-fade-leave-to {
  opacity: 0;
}

/* Overlay transitions */
.overlay-enter-active {
  animation: fade-in 200ms ease both;
}

.overlay-leave-active {
  animation: fade-out 150ms ease both;
}

.overlay-enter-active .detail-panel {
  animation: scale-in 250ms ease-out both;
}

.overlay-leave-active .detail-panel {
  animation: fade-out 150ms ease both;
}

@media (max-width: 600px) {
  .admin-page { padding: var(--space-4); }
  .stats-grid { grid-template-columns: repeat(2, 1fr); }
  .row-date { display: none; }
  .tab-bar {
    overflow-x: auto;
  }
}

/* Knowledge tab embed */
.knowledge-tab :deep(.knowledge-page) {
  max-width: none;
  padding: 0;
  min-height: auto;
}
</style>
