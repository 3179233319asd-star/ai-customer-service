<script setup lang="ts">
import { computed, ref } from 'vue'
import { AlertTriangle, TrendingUp } from 'lucide-vue-next'

export interface UsageDailyChartProps {
  daily: Array<{
    usage_date: string
    message_count: number
    assistant_message_count: number
    unique_users: number
    llm_error_count: number
    llm_request_count: number
  }>
}

const props = defineProps<UsageDailyChartProps>()

const tooltip = ref<{ x: number; y: number; date: string; items: { label: string; value: number; color: string }[] } | null>(null)
const container = ref<HTMLDivElement>()

const chartData = computed(() => {
  const data = props.daily
  if (!data.length) return { maxVal: 0, bars: [] }

  const maxVal = Math.max(
    ...data.map((d) => Math.max(d.message_count, d.assistant_message_count, d.llm_request_count)),
    1,
  )

  return {
    maxVal,
    bars: data.map((d) => {
      const msgH = (d.message_count / maxVal) * 100
      const asstH = (d.assistant_message_count / maxVal) * 100
      const reqH = (d.llm_request_count / maxVal) * 100
      const errRatio = d.llm_request_count > 0 ? d.llm_error_count / d.llm_request_count : 0
      return {
        date: d.usage_date,
        label: d.usage_date.slice(5),
        msgH,
        asstH,
        reqH,
        errRatio,
        raw: d,
      }
    }),
  }
})

const maxUniqueUsers = computed(() => Math.max(...chartData.value.bars.map((bar) => bar.raw.unique_users), 1))
const totalMessages = computed(() => props.daily.reduce((sum, day) => sum + day.message_count, 0))
const totalUsers = computed(() => props.daily.reduce((sum, day) => sum + day.unique_users, 0))
const totalErrors = computed(() => props.daily.reduce((sum, day) => sum + day.llm_error_count, 0))

function formatY(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(0)}k`
  return String(n)
}

function showTooltip(e: MouseEvent, bar: (typeof chartData.value.bars)[number]) {
  const rect = (e.currentTarget as HTMLElement).getBoundingClientRect()
  const containerRect = container.value!.getBoundingClientRect()
  tooltip.value = {
    x: rect.left - containerRect.left + rect.width / 2,
    y: rect.top - containerRect.top,
    date: bar.date,
    items: [
      { label: '总消息', value: bar.raw.message_count, color: 'var(--color-action)' },
      { label: 'AI 回复', value: bar.raw.assistant_message_count, color: '#10b981' },
      { label: 'LLM 请求', value: bar.raw.llm_request_count, color: '#8b5cf6' },
      { label: '活跃用户', value: bar.raw.unique_users, color: 'var(--color-danger)' },
      { label: 'LLM 错误', value: bar.raw.llm_error_count, color: '#f59e0b' },
    ],
  }
}

function hideTooltip() {
  tooltip.value = null
}
</script>

<template>
  <div v-if="props.daily.length === 0" class="chart-empty">
    <TrendingUp :size="20" aria-hidden="true" />
    <span>暂无每日数据</span>
  </div>

  <div v-else ref="container" class="usage-chart">
    <div class="chart-summary">
      <div class="summary-item">
        <span class="summary-value">{{ totalMessages }}</span>
        <span class="summary-label">时段总消息</span>
      </div>
      <div class="summary-item">
        <span class="summary-value">{{ totalUsers }}</span>
        <span class="summary-label">累计活跃用户</span>
      </div>
      <div class="summary-item">
        <span class="summary-value">{{ totalErrors }}</span>
        <span class="summary-label">总 LLM 错误</span>
      </div>
      <div class="summary-item">
        <span class="summary-value">{{ props.daily.length }}</span>
        <span class="summary-label">天数</span>
      </div>
    </div>

    <div class="chart-legend">
      <span class="legend-item">
        <span class="legend-swatch" style="background:var(--color-action);opacity:0.75" />
        总消息
      </span>
      <span class="legend-item">
        <span class="legend-swatch" style="background:#10b981;opacity:0.75" />
        AI 回复
      </span>
      <span class="legend-item">
        <span class="legend-swatch" style="background:#8b5cf6;opacity:0.75" />
        LLM 请求
      </span>
      <span class="legend-item">
        <span class="legend-dot" style="background:var(--color-danger)" />
        活跃用户
      </span>
    </div>

    <div v-if="totalErrors > 0" class="error-banner">
      <AlertTriangle :size="14" aria-hidden="true" />
      <span>
        时段内有
        <strong>{{ totalErrors }}</strong>
        次 LLM 调用错误，错误较多的日期会显示红色边框。
      </span>
    </div>

    <div class="chart-area">
      <div class="y-axis">
        <span v-for="tick in 5" :key="tick" class="y-tick">
          {{ formatY(Math.round((chartData.maxVal * (6 - tick)) / 5)) }}
        </span>
      </div>

      <div class="bars-container" :style="{ '--bar-count': chartData.bars.length }">
        <div class="grid-lines">
          <div v-for="tick in 4" :key="tick" class="grid-line" :style="{ bottom: `${(tick / 5) * 100}%` }" />
        </div>

        <div
          v-for="bar in chartData.bars"
          :key="bar.date"
          class="bar-group"
          @mouseenter="showTooltip($event, bar)"
          @mouseleave="hideTooltip"
        >
          <div class="bar-stack">
            <div
              class="bar-segment msg"
              :style="{ height: bar.msgH + '%' }"
              :title="`${bar.date}: ${bar.raw.message_count} 条消息`"
            />
            <div
              class="bar-segment asst"
              :style="{ height: bar.asstH + '%' }"
              :title="`${bar.date}: ${bar.raw.assistant_message_count} 条 AI 回复`"
            />
            <div
              class="bar-segment llm"
              :style="{ height: bar.reqH + '%' }"
              :title="`${bar.date}: ${bar.raw.llm_request_count} 次 LLM 请求`"
            />
          </div>
          <div
            v-if="bar.raw.llm_error_count > 0"
            class="bar-error-indicator"
            :style="{ opacity: Math.min(0.3 + bar.errRatio, 1) }"
          />
          <div
            class="user-dot"
            :style="{ bottom: `${(bar.raw.unique_users / maxUniqueUsers) * 95}%` }"
            :title="`${bar.date}: ${bar.raw.unique_users} 活跃用户`"
          />
          <span class="x-label">{{ bar.label }}</span>
        </div>
      </div>
    </div>

    <Teleport to="body">
      <div
        v-if="tooltip"
        class="chart-tooltip"
        :style="{
          left: container ? container.getBoundingClientRect().left + tooltip.x + 'px' : '0px',
          top: container ? container.getBoundingClientRect().top + tooltip.y - 12 + 'px' : '0px',
        }"
      >
        <div class="tooltip-header">{{ tooltip.date }}</div>
        <div v-for="item in tooltip.items" :key="item.label" class="tooltip-row">
          <span class="tooltip-swatch" :style="{ background: item.color }" />
          <span class="tooltip-label">{{ item.label }}</span>
          <span class="tooltip-value">{{ item.value.toLocaleString() }}</span>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.chart-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
  padding: var(--space-8);
  color: var(--color-text-muted);
  font-size: 0.875rem;
  border: 1px dashed var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
}

.usage-chart {
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  padding: var(--space-4);
  position: relative;
}

.chart-summary {
  display: flex;
  gap: var(--space-4);
  margin-bottom: var(--space-4);
  flex-wrap: wrap;
}

.summary-item {
  display: flex;
  flex-direction: column;
}

.summary-value {
  font-size: 1.125rem;
  font-weight: 700;
  color: var(--color-text);
}

.summary-label {
  font-size: 0.75rem;
  color: var(--color-text-muted);
}

.chart-legend {
  display: flex;
  gap: var(--space-4);
  margin-bottom: var(--space-3);
  font-size: 0.8rem;
  color: var(--color-text-muted);
  flex-wrap: wrap;
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.legend-swatch {
  width: 10px;
  height: 10px;
  border-radius: 2px;
  flex-shrink: 0;
}

.legend-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
}

.error-banner {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2) var(--space-3);
  margin-bottom: var(--space-3);
  border-radius: var(--radius-sm);
  background: color-mix(in srgb, #f59e0b 10%, transparent);
  border: 1px solid color-mix(in srgb, #f59e0b 25%, transparent);
  font-size: 0.8rem;
  color: var(--color-text-muted);
}

.error-banner strong {
  color: var(--color-danger);
}

.chart-area {
  display: flex;
  gap: var(--space-1);
  min-height: 220px;
}

.y-axis {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding-bottom: 22px;
  width: 40px;
  flex-shrink: 0;
}

.y-tick {
  font-size: 0.65rem;
  color: var(--color-text-muted);
  text-align: right;
  line-height: 1;
}

.bars-container {
  flex: 1;
  display: flex;
  gap: 2px;
  align-items: flex-end;
  position: relative;
  padding-bottom: 22px;
  min-height: 200px;
}

.grid-lines {
  position: absolute;
  inset: 0 0 22px 0;
  pointer-events: none;
}

.grid-line {
  position: absolute;
  left: 0;
  right: 0;
  border-bottom: 1px dashed var(--color-border);
  opacity: 0.5;
}

.bar-group {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  height: 100%;
  position: relative;
  cursor: pointer;
  min-width: 10px;
}

.bar-stack {
  width: 100%;
  max-width: 32px;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  gap: 0;
  height: 100%;
  position: relative;
}

.bar-segment {
  width: 100%;
  border-radius: 2px 2px 0 0;
  transition: opacity 120ms;
  position: relative;
}

.bar-segment.msg {
  background: var(--color-action);
  opacity: 0.75;
  z-index: 3;
}

.bar-segment.asst {
  background: #10b981;
  opacity: 0.75;
  z-index: 2;
}

.bar-segment.llm {
  background: #8b5cf6;
  opacity: 0.75;
  z-index: 1;
}

.bar-group:hover .bar-segment {
  opacity: 1;
}

.bar-group:hover .bar-segment.msg {
  filter: brightness(1.1);
}

.bar-error-indicator {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  border: 1.5px solid var(--color-danger);
  border-radius: 4px;
  pointer-events: none;
  max-width: 32px;
  margin: 0 auto;
}

.user-dot {
  position: absolute;
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--color-danger);
  left: 50%;
  transform: translateX(-50%);
  pointer-events: none;
  z-index: 5;
}

.x-label {
  position: absolute;
  bottom: 0;
  font-size: 0.6rem;
  color: var(--color-text-muted);
  white-space: nowrap;
  transform: rotate(-30deg);
  transform-origin: top left;
  left: 50%;
  margin-top: 2px;
}

.chart-tooltip {
  position: fixed;
  z-index: 100;
  transform: translate(-50%, -100%);
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  box-shadow: 0 8px 24px rgb(0 0 0 / 12%);
  padding: var(--space-2) var(--space-3);
  pointer-events: none;
  min-width: 140px;
}

.tooltip-header {
  font-size: 0.8rem;
  font-weight: 600;
  margin-bottom: var(--space-1);
  padding-bottom: var(--space-1);
  border-bottom: 1px solid var(--color-border);
  color: var(--color-text);
}

.tooltip-row {
  display: flex;
  align-items: center;
  gap: var(--space-1);
  font-size: 0.75rem;
  padding: 1px 0;
}

.tooltip-swatch {
  width: 8px;
  height: 8px;
  border-radius: 2px;
  flex-shrink: 0;
}

.tooltip-label {
  color: var(--color-text-muted);
  flex: 1;
}

.tooltip-value {
  font-weight: 600;
  color: var(--color-text);
  text-align: right;
}

@media (max-width: 600px) {
  .chart-summary {
    gap: var(--space-2);
  }

  .summary-value {
    font-size: 0.95rem;
  }

  .chart-area {
    min-height: 160px;
  }

  .bars-container {
    min-height: 160px;
  }

  .x-label {
    font-size: 0.5rem;
  }
}
</style>
