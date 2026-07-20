import type { AdminFeedbackStats, AdminMessageItem, AdminUsageStats } from '@/types/admin'

export type DateRangePreset = 'last7' | 'last30' | 'month'
export type InsightTone = 'healthy' | 'warning' | 'risk'

export interface DisplayMetric {
  label: string
  value: number | null
  display: string
  tone: InsightTone
}

export interface DerivedUsageMetrics {
  llmErrorRate: DisplayMetric
  messagesPerUser: DisplayMetric
  assistantShare: DisplayMetric
  feedbackCoverage: DisplayMetric
}

export interface OverviewInsight {
  title: string
  detail: string
  tone: InsightTone
}

function toDateString(date: Date): string {
  return date.toISOString().slice(0, 10)
}

function percentMetric(
  label: string,
  numerator: number,
  denominator: number,
  riskAt?: number,
  warningBelow?: number,
): DisplayMetric {
  if (denominator === 0) {
    return { label, value: null, display: '-', tone: 'healthy' }
  }

  const value = numerator / denominator
  const tone =
    riskAt !== undefined && value > riskAt
      ? 'risk'
      : warningBelow !== undefined && value < warningBelow
        ? 'warning'
        : 'healthy'
  return { label, value, display: `${(value * 100).toFixed(1)}%`, tone }
}

function decimalMetric(label: string, numerator: number, denominator: number): DisplayMetric {
  if (denominator === 0) {
    return { label, value: null, display: '-', tone: 'healthy' }
  }

  const value = numerator / denominator
  return { label, value, display: value.toFixed(1), tone: 'healthy' }
}

export function getDateRangePreset(
  preset: DateRangePreset,
  now = new Date(),
): { from: string; to: string } {
  const end = new Date(now)
  const start = new Date(now)

  if (preset === 'last7') start.setDate(end.getDate() - 6)
  if (preset === 'last30') start.setDate(end.getDate() - 29)
  if (preset === 'month') start.setDate(1)

  return { from: toDateString(start), to: toDateString(end) }
}

export function calculateDerivedUsageMetrics(
  usage: AdminUsageStats | null,
  feedback: AdminFeedbackStats | null,
): DerivedUsageMetrics {
  const data = usage ?? {
    unique_users: 0,
    message_count: 0,
    assistant_message_count: 0,
    upload_count: 0,
    retrieval_count: 0,
    prompt_tokens: 0,
    completion_tokens: 0,
    embedding_tokens: 0,
    llm_request_count: 0,
    llm_error_count: 0,
  }

  return {
    llmErrorRate: percentMetric('LLM 错误率', data.llm_error_count, data.llm_request_count, 0.05),
    messagesPerUser: decimalMetric('人均消息数', data.message_count, data.unique_users),
    assistantShare: percentMetric('助手回复占比', data.assistant_message_count, data.message_count),
    feedbackCoverage: percentMetric(
      '反馈覆盖率',
      feedback?.total ?? 0,
      data.assistant_message_count,
      undefined,
      0.05,
    ),
  }
}

export function buildOverviewInsights(metrics: DerivedUsageMetrics): OverviewInsight[] {
  const insights: OverviewInsight[] = []

  if (metrics.llmErrorRate.tone === 'risk') {
    insights.push({
      title: 'LLM 错误率偏高',
      detail: `当前错误率 ${metrics.llmErrorRate.display}，建议优先检查模型服务和调用日志。`,
      tone: 'risk',
    })
  }

  if (metrics.feedbackCoverage.tone === 'warning') {
    insights.push({
      title: '反馈样本偏少',
      detail: `当前反馈覆盖率 ${metrics.feedbackCoverage.display}，可引导管理员关注低评分会话。`,
      tone: 'warning',
    })
  }

  if (insights.length === 0) {
    insights.push({
      title: '运营状态平稳',
      detail: '当前关键指标未触发风险阈值。',
      tone: 'healthy',
    })
  }

  return insights
}

export function sumSessionMessageTokens(
  messages: AdminMessageItem[],
): { promptTokens: number; completionTokens: number; totalTokens: number } {
  const promptTokens = messages.reduce((sum, msg) => sum + msg.prompt_tokens, 0)
  const completionTokens = messages.reduce((sum, msg) => sum + msg.completion_tokens, 0)
  return { promptTokens, completionTokens, totalTokens: promptTokens + completionTokens }
}
