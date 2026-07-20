<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, type Component } from 'vue'
import {
  AlertCircle,
  BarChart3,
  BookOpen,
  Calendar,
  ChevronRight,
  ClipboardCopy,
  Download,
  FileText,
  MessageSquare,
  RefreshCw,
  Search,
  SlidersHorizontal,
  ThumbsUp,
  TrendingUp,
  Users,
  X,
} from 'lucide-vue-next'
import SkeletonLoader from '@/components/shared/SkeletonLoader.vue'
import EmptyState from '@/components/shared/EmptyState.vue'
import NumberTicker from '@/components/shared/NumberTicker.vue'
import CardSpotlight from '@/components/shared/CardSpotlight.vue'
import UsageDailyChart from '@/components/admin/UsageDailyChart.vue'
import KnowledgeManagementView from '@/views/knowledge/KnowledgeManagementView.vue'
import { ApiError } from '@/api/client'
import * as adminApi from '@/api/admin'
import { useToastStore } from '@/stores/toast'
import {
  buildOverviewInsights,
  calculateDerivedUsageMetrics,
  getDateRangePreset,
  sumSessionMessageTokens,
  type DateRangePreset,
} from '@/utils/adminMetrics'
import type {
  AdminDailyUsagePoint,
  AdminFeedbackStats,
  AdminSessionDetailPayload,
  AdminSessionSummary,
  AdminUsageStats,
} from '@/types/admin'

interface StatCard {
  icon?: Component
  value: number
  label: string
  warn?: boolean
}

const PAGE_SIZE = 20
const toast = useToastStore()

const activeTab = ref<'overview' | 'sessions' | 'knowledge'>('overview')
const initialRange = getDateRangePreset('last30')
const dateFrom = ref(initialRange.from)
const dateTo = ref(initialRange.to)
const dateRangePreset = ref<DateRangePreset>('last30')

const usageStats = ref<AdminUsageStats | null>(null)
const usageLoading = ref(false)
const usageError = ref('')

const dailyData = ref<AdminDailyUsagePoint[]>([])
const dailyLoading = ref(false)
const dailyError = ref('')

const feedbackStats = ref<AdminFeedbackStats | null>(null)
const feedbackLoading = ref(false)

const sessions = ref<AdminSessionSummary[]>([])
const sessionsTotal = ref(0)
const sessionsOffset = ref(0)
const sessionsLoading = ref(false)
const sessionsError = ref('')
const sessionQuery = ref('')
const sessionStatus = ref('')
const sessionMinRating = ref('')
const sessionSort = ref('last_message_at')
const sessionOrder = ref<'asc' | 'desc'>('desc')

const selectedSession = ref<AdminSessionDetailPayload | null>(null)
const detailLoading = ref(false)
const exporting = ref(false)

const hasMoreSessions = computed(() => sessionsOffset.value + PAGE_SIZE < sessionsTotal.value)
const currentPage = computed(() => Math.floor(sessionsOffset.value / PAGE_SIZE) + 1)
const totalPages = computed(() => Math.ceil(sessionsTotal.value / PAGE_SIZE) || 1)
const hasInvalidDateRange = computed(() => Boolean(dateFrom.value && dateTo.value && dateFrom.value > dateTo.value))
const derivedUsageMetrics = computed(() => calculateDerivedUsageMetrics(usageStats.value, feedbackStats.value))
const derivedUsageCards = computed(() => Object.values(derivedUsageMetrics.value))
const overviewInsights = computed(() => buildOverviewInsights(derivedUsageMetrics.value))
const selectedSessionTokenTotals = computed(() => sumSessionMessageTokens(selectedSession.value?.messages ?? []))

const statCards = computed<StatCard[]>(() => {
  if (!usageStats.value) return []
  return [
    { icon: Users, value: usageStats.value.unique_users, label: '活跃用户' },
    { icon: MessageSquare, value: usageStats.value.message_count, label: '总消息' },
    { icon: ThumbsUp, value: usageStats.value.assistant_message_count, label: 'AI 回复' },
    { icon: FileText, value: usageStats.value.upload_count, label: '文档上传' },
    { value: usageStats.value.prompt_tokens, label: 'Prompt Token' },
    { value: usageStats.value.completion_tokens, label: 'Completion Token' },
    { value: usageStats.value.retrieval_count, label: '检索次数' },
    { value: usageStats.value.llm_error_count, label: 'LLM 错误', warn: true },
    { value: usageStats.value.llm_request_count, label: 'LLM 请求' },
    { value: usageStats.value.embedding_tokens, label: 'Embedding Token' },
  ]
})

function formatDate(iso: string | null): string {
  if (!iso) return '-'
  return new Date(iso).toLocaleString('zh-CN')
}

function statusLabel(status: string): string {
  const labels: Record<string, string> = {
    active: '活跃',
    closed: '已关闭',
    archived: '已归档',
  }
  return labels[status] ?? status
}

function roleLabel(role: string): string {
  return role === 'assistant' ? 'AI' : '用户'
}

function formatRating(rating: number | null): string {
  if (rating == null) return '-'
  return rating.toFixed(1)
}

async function loadUsage(): Promise<void> {
  usageLoading.value = true
  usageError.value = ''
  try {
    usageStats.value = await adminApi.getUsageStats(dateFrom.value, dateTo.value)
  } catch (err) {
    usageError.value = err instanceof ApiError ? err.message : '加载用量统计失败'
  } finally {
    usageLoading.value = false
  }
}

async function loadDaily(): Promise<void> {
  dailyLoading.value = true
  dailyError.value = ''
  try {
    const res = await adminApi.getDailyUsage(dateFrom.value, dateTo.value)
    dailyData.value = res.daily
  } catch (err) {
    dailyError.value = err instanceof ApiError ? err.message : '加载每日数据失败'
  } finally {
    dailyLoading.value = false
  }
}

async function loadFeedback(): Promise<void> {
  feedbackLoading.value = true
  try {
    feedbackStats.value = await adminApi.getFeedbackStats()
  } catch {
    feedbackStats.value = null
  } finally {
    feedbackLoading.value = false
  }
}

async function loadSessions(): Promise<void> {
  sessionsLoading.value = true
  sessionsError.value = ''
  try {
    const data = await adminApi.listSessions({
      offset: sessionsOffset.value,
      limit: PAGE_SIZE,
      q: sessionQuery.value,
      status: sessionStatus.value,
      minRating: sessionMinRating.value ? Number(sessionMinRating.value) : undefined,
      sort: sessionSort.value,
      order: sessionOrder.value,
    })
    sessions.value = data.sessions
    sessionsTotal.value = data.total
  } catch (err) {
    sessionsError.value = err instanceof ApiError ? err.message : '加载会话列表失败'
  } finally {
    sessionsLoading.value = false
  }
}

async function refreshOverview(): Promise<void> {
  await Promise.all([loadUsage(), loadDaily(), loadFeedback()])
}

function applyDateRange(): void {
  if (hasInvalidDateRange.value) {
    toast.error('开始日期不能晚于结束日期')
    return
  }
  void refreshOverview()
}

function applyPreset(preset: DateRangePreset): void {
  dateRangePreset.value = preset
  const range = getDateRangePreset(preset)
  dateFrom.value = range.from
  dateTo.value = range.to
  applyDateRange()
}

async function goToPage(newOffset: number): Promise<void> {
  sessionsOffset.value = newOffset
  await loadSessions()
}

async function applySessionFilters(): Promise<void> {
  sessionsOffset.value = 0
  await loadSessions()
}

async function clearSessionFilters(): Promise<void> {
  sessionQuery.value = ''
  sessionStatus.value = ''
  sessionMinRating.value = ''
  sessionSort.value = 'last_message_at'
  sessionOrder.value = 'desc'
  sessionsOffset.value = 0
  await loadSessions()
}

async function showDetail(uuid: string): Promise<void> {
  detailLoading.value = true
  try {
    selectedSession.value = await adminApi.getSessionDetail(uuid)
  } catch {
    selectedSession.value = null
    toast.error('加载会话详情失败')
  } finally {
    detailLoading.value = false
  }
}

function closeDetail(): void {
  selectedSession.value = null
}

async function copyMessage(content: string): Promise<void> {
  try {
    await navigator.clipboard.writeText(content)
    toast.success('消息内容已复制')
  } catch {
    toast.error('复制失败，请手动选择文本')
  }
}

async function exportCsv(): Promise<void> {
  exporting.value = true
  try {
    await adminApi.exportSessionsCsv()
    toast.success('导出成功')
  } catch {
    toast.error('导出失败，请稍后重试')
  } finally {
    exporting.value = false
  }
}

function handleKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape' && selectedSession.value) {
    closeDetail()
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
  void refreshOverview()
  void loadSessions()
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
})
</script>

<template>
  <main class="admin-page">
    <header class="page-header">
      <div>
        <h1>管理后台</h1>
        <p>查看用量、反馈、会话记录和知识库状态。</p>
      </div>
    </header>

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

    <section v-if="activeTab === 'overview'" key="overview" class="overview-tab">
      <div class="date-filter-bar">
        <div class="preset-group" aria-label="快捷日期范围">
          <button
            v-for="preset in [
              { key: 'last7', label: '近 7 天' },
              { key: 'last30', label: '近 30 天' },
              { key: 'month', label: '本月' },
            ]"
            :key="preset.key"
            type="button"
            :class="{ active: dateRangePreset === preset.key }"
            @click="applyPreset(preset.key as DateRangePreset)"
          >
            {{ preset.label }}
          </button>
        </div>
        <Calendar :size="16" aria-hidden="true" />
        <label>
          从
          <input v-model="dateFrom" type="date" :max="dateTo" />
        </label>
        <label>
          至
          <input v-model="dateTo" type="date" :min="dateFrom" />
        </label>
        <button type="button" class="apply-btn" :disabled="hasInvalidDateRange" @click="applyDateRange">
          应用
        </button>
        <button type="button" class="ghost-btn" @click="refreshOverview">
          <RefreshCw :size="14" aria-hidden="true" />
          刷新
        </button>
      </div>

      <p v-if="hasInvalidDateRange" class="field-error">开始日期不能晚于结束日期</p>

      <h2>用量概览</h2>

      <div v-if="usageLoading" class="loading-state">
        <div class="skeleton-grid">
          <div v-for="n in 10" :key="n" class="skeleton-card">
            <SkeletonLoader width="60%" height="24px" />
            <SkeletonLoader width="80%" height="12px" />
          </div>
        </div>
      </div>

      <div v-else-if="usageError" class="error-state">
        <AlertCircle :size="20" aria-hidden="true" />
        <p>{{ usageError }}</p>
      </div>

      <div v-else-if="usageStats" class="stats-grid">
        <CardSpotlight
          v-for="(card, idx) in statCards"
          :key="card.label"
          :class="{ warn: card.warn }"
          :style="{ animationDelay: `${idx * 50}ms` }"
          class="stat-card stat-card-enter"
        >
          <div class="stat-card-inner">
            <component :is="card.icon" v-if="card.icon" :size="20" aria-hidden="true" />
            <span class="stat-value">
              <NumberTicker :value="card.value" :decimal-places="0" />
            </span>
            <span class="stat-label">{{ card.label }}</span>
          </div>
        </CardSpotlight>
      </div>

      <div class="derived-grid">
        <article v-for="metric in derivedUsageCards" :key="metric.label" class="derived-card" :class="metric.tone">
          <span>{{ metric.label }}</span>
          <strong>{{ metric.display }}</strong>
        </article>
      </div>

      <div class="insight-panel">
        <article v-for="insight in overviewInsights" :key="insight.title" class="insight-item" :class="insight.tone">
          <strong>{{ insight.title }}</strong>
          <span>{{ insight.detail }}</span>
        </article>
      </div>

      <h2 class="section-title">
        <TrendingUp :size="18" aria-hidden="true" />
        每日问答趋势
      </h2>

      <div v-if="dailyLoading" class="loading-state">
        <SkeletonLoader width="100%" height="200px" />
      </div>

      <div v-else-if="dailyError" class="error-state">
        <AlertCircle :size="20" aria-hidden="true" />
        <p>{{ dailyError }}</p>
      </div>

      <UsageDailyChart v-else :daily="dailyData" />

      <h2 class="section-title">反馈统计</h2>

      <div v-if="feedbackLoading" class="loading-state">
        <SkeletonLoader width="100%" height="60px" />
      </div>

      <div v-else-if="feedbackStats" class="feedback-panel">
        <div v-if="feedbackStats.total === 0" class="empty-state compact">
          <EmptyState :icon="ThumbsUp" title="暂无反馈数据" />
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
            <div v-for="(count, rating) in feedbackStats.rating_distribution" :key="rating" class="fb-bar-row">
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
            <span v-for="(count, category) in feedbackStats.category_counts" :key="category" class="fb-tag">
              {{ category }}：{{ count }}
            </span>
          </div>
        </div>
      </div>
    </section>

    <section v-if="activeTab === 'sessions'" key="sessions" class="sessions-tab">
      <form class="session-toolbar" @submit.prevent="applySessionFilters">
        <label class="search-field">
          <Search :size="16" aria-hidden="true" />
          <input v-model="sessionQuery" type="search" placeholder="搜索标题、邮箱或姓名" />
        </label>
        <select v-model="sessionStatus" @change="applySessionFilters">
          <option value="">全部状态</option>
          <option value="active">活跃</option>
          <option value="closed">已关闭</option>
          <option value="archived">已归档</option>
        </select>
        <select v-model="sessionMinRating" @change="applySessionFilters">
          <option value="">全部评分</option>
          <option value="5">5 分</option>
          <option value="4">4 分及以上</option>
          <option value="3">3 分及以上</option>
        </select>
        <select v-model="sessionSort" @change="applySessionFilters">
          <option value="last_message_at">最近消息</option>
          <option value="created_at">创建时间</option>
          <option value="message_count">消息数</option>
          <option value="average_rating">平均评分</option>
        </select>
        <select v-model="sessionOrder" @change="applySessionFilters">
          <option value="desc">降序</option>
          <option value="asc">升序</option>
        </select>
        <button type="submit" class="apply-btn">
          <SlidersHorizontal :size="14" aria-hidden="true" />
          筛选
        </button>
        <button type="button" class="ghost-btn" @click="clearSessionFilters">清空</button>
        <button type="button" class="ghost-btn" :disabled="sessionsLoading" @click="loadSessions">
          <RefreshCw :size="14" aria-hidden="true" />
          刷新
        </button>
      </form>

      <div class="list-header">
        <span>当前 {{ sessions.length }} 条，共 {{ sessionsTotal }} 条会话</span>
        <button type="button" class="export-btn" :disabled="exporting" @click="exportCsv">
          <Download :size="14" aria-hidden="true" />
          {{ exporting ? '导出中...' : '导出 CSV' }}
        </button>
      </div>

      <div v-if="sessionsLoading" class="loading-state">
        <div v-for="n in 6" :key="n" class="skeleton-row-item">
          <SkeletonLoader width="50%" height="16px" />
          <SkeletonLoader width="35%" height="12px" />
        </div>
      </div>

      <div v-else-if="sessionsError" class="error-state">
        <AlertCircle :size="20" aria-hidden="true" />
        <p>{{ sessionsError }}</p>
      </div>

      <div v-else-if="sessions.length === 0" class="empty-state">
        <EmptyState :icon="MessageSquare" title="暂无会话记录" />
      </div>

      <div v-else class="session-list">
        <button v-for="s in sessions" :key="s.uuid" type="button" class="session-row" @click="showDetail(s.uuid)">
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
            <span v-if="s.feedback_count > 0" class="row-rating">
              <ThumbsUp :size="14" aria-hidden="true" />
              {{ formatRating(s.average_rating) }}
              <span class="row-fb-count">({{ s.feedback_count }})</span>
            </span>
            <span class="row-date">{{ formatDate(s.last_message_at) }}</span>
            <ChevronRight :size="16" aria-hidden="true" />
          </div>
        </button>
      </div>

      <div v-if="hasMoreSessions || sessionsOffset > 0" class="pagination">
        <button type="button" :disabled="sessionsOffset === 0" @click="goToPage(Math.max(0, sessionsOffset - PAGE_SIZE))">
          上一页
        </button>
        <span>{{ currentPage }} / {{ totalPages }}</span>
        <button type="button" :disabled="!hasMoreSessions" @click="goToPage(sessionsOffset + PAGE_SIZE)">
          下一页
        </button>
      </div>
    </section>

    <section v-if="activeTab === 'knowledge'" key="knowledge" class="knowledge-tab">
      <KnowledgeManagementView />
    </section>

    <Transition name="overlay">
      <div v-if="selectedSession" class="detail-overlay" @click.self="closeDetail">
        <div class="detail-panel" role="dialog" aria-modal="true" aria-labelledby="session-detail-title">
          <header class="detail-header">
            <h2 id="session-detail-title">{{ selectedSession.session.title || '会话详情' }}</h2>
            <button type="button" class="close-btn" aria-label="关闭" @click="closeDetail">
              <X :size="18" aria-hidden="true" />
            </button>
          </header>

          <div class="audit-summary">
            <span>用户：{{ selectedSession.session.owner.full_name || selectedSession.session.owner.email }}</span>
            <span>邮箱：{{ selectedSession.session.owner.email }}</span>
            <span>状态：{{ statusLabel(selectedSession.session.status) }}</span>
            <span>创建：{{ formatDate(selectedSession.session.created_at) }}</span>
            <span>最近消息：{{ formatDate(selectedSession.session.last_message_at) }}</span>
            <span>消息：{{ selectedSession.session.message_count }}</span>
            <span>反馈：{{ selectedSession.session.feedback_count }}</span>
            <span>平均评分：{{ formatRating(selectedSession.session.average_rating) }}</span>
            <span>Token：{{ selectedSessionTokenTotals.totalTokens }}</span>
          </div>

          <div v-if="detailLoading" class="loading-state">
            <div class="skeleton-msg-list">
              <div v-for="n in 4" :key="n" class="skeleton-msg">
                <SkeletonLoader width="30%" height="14px" />
                <SkeletonLoader width="100%" height="48px" />
              </div>
            </div>
          </div>

          <div v-else class="message-list">
            <div v-if="selectedSession.messages.length === 0" class="empty-state compact">
              <EmptyState :icon="MessageSquare" title="暂无消息" />
            </div>
            <article
              v-for="msg in selectedSession.messages"
              v-else
              :key="msg.uuid"
              class="msg-bubble"
              :class="{ assistant: msg.role === 'assistant' }"
            >
              <div class="msg-head">
                <span class="msg-role">{{ roleLabel(msg.role) }}</span>
                <span class="msg-time">{{ formatDate(msg.created_at) }}</span>
                <span v-if="msg.model_name" class="msg-model">{{ msg.model_name }}</span>
                <span v-if="msg.prompt_tokens || msg.completion_tokens" class="msg-tokens">
                  {{ msg.prompt_tokens }}+{{ msg.completion_tokens }} tokens
                </span>
                <span v-if="msg.finish_reason" class="msg-model">{{ msg.finish_reason }}</span>
                <button type="button" class="copy-msg-btn" aria-label="复制消息内容" @click="copyMessage(msg.content)">
                  <ClipboardCopy :size="14" aria-hidden="true" />
                </button>
              </div>
              <p class="msg-content">{{ msg.content }}</p>
            </article>
          </div>
        </div>
      </div>
    </Transition>
  </main>
</template>

<style scoped>
.admin-page {
  max-width: 1120px;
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

.page-header h1 {
  margin: 0;
  font-size: 1.25rem;
}

.page-header p {
  margin: 4px 0 0;
  color: var(--color-text-muted);
  font-size: 0.9rem;
}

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
  white-space: nowrap;
}

.tab-bar button.active {
  color: var(--color-action);
  border-color: color-mix(in srgb, var(--color-action) 18%, var(--color-border));
  background: color-mix(in srgb, var(--color-action) 9%, transparent);
}

h2 {
  font-size: 1rem;
  margin: 0 0 var(--space-3);
}

.section-title {
  margin-top: var(--space-8);
  display: flex;
  align-items: center;
  gap: var(--space-1);
}

.date-filter-bar,
.session-toolbar {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-2) var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  margin-bottom: var(--space-5);
  font-size: 0.875rem;
  flex-wrap: wrap;
}

.date-filter-bar label,
.search-field {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--color-text-muted);
}

.date-filter-bar input[type="date"],
.session-toolbar input,
.session-toolbar select {
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  padding: 4px var(--space-2);
  font: inherit;
  font-size: 0.85rem;
  background: var(--color-canvas);
  color: var(--color-text);
}

.search-field {
  flex: 1 1 240px;
  min-width: 220px;
  padding: 0 var(--space-2);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-canvas);
}

.search-field input {
  min-width: 0;
  width: 100%;
  border: none;
  background: transparent;
}

.preset-group {
  display: inline-flex;
  gap: 4px;
  padding: 2px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-canvas);
}

.preset-group button,
.apply-btn,
.ghost-btn {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  border-radius: var(--radius-sm);
  padding: 4px var(--space-3);
  font: inherit;
  font-size: 0.85rem;
  cursor: pointer;
}

.preset-group button {
  border: none;
  background: transparent;
  color: var(--color-text-muted);
}

.preset-group button.active,
.apply-btn {
  border: 1px solid var(--color-action);
  background: var(--color-action);
  color: #fff;
}

.ghost-btn {
  border: 1px solid var(--color-border);
  background: var(--color-surface);
  color: var(--color-text);
}

.apply-btn:disabled,
.ghost-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.field-error {
  margin: calc(var(--space-4) * -1) 0 var(--space-4);
  color: var(--color-danger);
  font-size: 0.82rem;
}

.stats-grid,
.derived-grid {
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

.derived-grid {
  margin-top: var(--space-3);
}

.derived-card,
.insight-item {
  display: grid;
  gap: 4px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  padding: var(--space-3) var(--space-4);
}

.derived-card span {
  color: var(--color-text-muted);
  font-size: 0.8rem;
}

.derived-card strong {
  font-size: 1.2rem;
}

.derived-card.risk,
.insight-item.risk {
  border-color: color-mix(in srgb, var(--color-danger) 35%, var(--color-border));
}

.derived-card.warning,
.insight-item.warning {
  border-color: color-mix(in srgb, #b7791f 35%, var(--color-border));
}

.insight-panel {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: var(--space-3);
  margin-top: var(--space-3);
}

.insight-item span {
  color: var(--color-text-muted);
  font-size: 0.82rem;
  line-height: 1.5;
}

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

.fb-rating {
  color: var(--color-action);
  font-weight: 600;
}

.fb-section h3 {
  font-size: 0.85rem;
  margin: 0 0 var(--space-2);
}

.fb-bars {
  display: grid;
  gap: var(--space-1);
}

.fb-bar-row {
  display: grid;
  grid-template-columns: 48px 1fr 32px;
  align-items: center;
  gap: var(--space-2);
}

.fb-bar-label {
  font-size: 0.8rem;
  color: var(--color-text-muted);
}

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

.fb-bar-count {
  font-size: 0.8rem;
  text-align: right;
}

.fb-tags {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.fb-tag {
  font-size: 0.8rem;
  padding: 2px var(--space-2);
  border-radius: var(--radius-sm);
  background: var(--color-canvas);
  border: 1px solid var(--color-border);
}

.list-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 0.85rem;
  color: var(--color-text-muted);
  padding: 0 var(--space-2);
  margin-bottom: var(--space-2);
}

.export-btn {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-text);
  padding: 4px var(--space-3);
  font-size: 0.8rem;
  cursor: pointer;
}

.export-btn:hover:not(:disabled) {
  border-color: var(--color-action);
  color: var(--color-action);
}

.export-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.session-list {
  display: grid;
  gap: var(--space-1);
}

.session-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  width: 100%;
  text-align: left;
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  color: var(--color-text);
  cursor: pointer;
  box-shadow: 0 1px 0 rgb(15 23 42 / 4%);
}

.session-row:hover {
  border-color: var(--color-action);
  transform: translateY(-1px);
}

.row-main {
  display: grid;
  gap: 2px;
  min-width: 0;
}

.row-title {
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.row-meta {
  font-size: 0.8rem;
  color: var(--color-text-muted);
}

.row-trailing {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  flex-shrink: 0;
}

.row-date {
  font-size: 0.8rem;
  color: var(--color-text-muted);
  white-space: nowrap;
}

.row-rating {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-size: 0.8rem;
  color: var(--color-action);
  font-weight: 600;
  white-space: nowrap;
}

.row-fb-count {
  font-weight: 400;
  color: var(--color-text-muted);
}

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

.pagination button:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.pagination span {
  font-size: 0.875rem;
  color: var(--color-text-muted);
}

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
  width: min(100%, 820px);
  max-height: 84vh;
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

.detail-header h2 {
  margin: 0;
  font-size: 1rem;
}

.close-btn {
  border: none;
  background: none;
  color: var(--color-text-muted);
  cursor: pointer;
  padding: var(--space-1);
  border-radius: var(--radius-sm);
}

.close-btn:hover {
  background: var(--color-canvas);
}

.audit-summary {
  display: flex;
  gap: var(--space-2);
  flex-wrap: wrap;
  padding: var(--space-3) var(--space-4);
  font-size: 0.8rem;
  color: var(--color-text-muted);
  border-bottom: 1px solid var(--color-border);
  background: var(--color-canvas);
}

.audit-summary span {
  padding: 2px var(--space-2);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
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
  flex-wrap: wrap;
}

.msg-role {
  font-size: 0.8rem;
  font-weight: 600;
}

.msg-model,
.msg-tokens,
.msg-time {
  font-size: 0.75rem;
  color: var(--color-text-muted);
}

.copy-msg-btn {
  margin-left: auto;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-text-muted);
  padding: 3px;
  cursor: pointer;
}

.copy-msg-btn:hover {
  color: var(--color-action);
  border-color: var(--color-action);
}

.msg-content {
  margin: 0;
  font-size: 0.9rem;
  line-height: 1.55;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.loading-state,
.error-state,
.empty-state,
.empty-text {
  display: grid;
  place-items: center;
  gap: var(--space-2);
  padding: var(--space-8);
  color: var(--color-text-muted);
}

.empty-state.compact {
  padding: var(--space-4);
}

.skeleton-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
  gap: var(--space-3);
  width: 100%;
}

.skeleton-card,
.skeleton-row-item {
  display: grid;
  gap: 8px;
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
}

.skeleton-row-item {
  width: 100%;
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

.error-state {
  color: var(--color-danger);
}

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

.knowledge-tab :deep(.knowledge-page) {
  max-width: none;
  padding: 0;
  min-height: auto;
}

@media (max-width: 720px) {
  .admin-page {
    padding: var(--space-4);
  }

  .tab-bar {
    overflow-x: auto;
  }

  .stats-grid,
  .derived-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .date-filter-bar,
  .session-toolbar {
    align-items: stretch;
  }

  .date-filter-bar label,
  .date-filter-bar input,
  .date-filter-bar button,
  .session-toolbar select,
  .session-toolbar button,
  .search-field {
    width: 100%;
  }

  .preset-group {
    width: 100%;
  }

  .preset-group button {
    flex: 1;
    justify-content: center;
  }

  .session-row {
    align-items: flex-start;
    flex-direction: column;
  }

  .row-trailing {
    width: 100%;
    justify-content: space-between;
  }

  .row-date {
    display: none;
  }

  .detail-overlay {
    padding: 0;
  }

  .detail-panel {
    width: 100%;
    height: 100dvh;
    max-height: 100dvh;
    border-radius: 0;
  }
}
</style>
