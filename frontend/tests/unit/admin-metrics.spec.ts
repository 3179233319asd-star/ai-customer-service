import { describe, expect, it } from 'vitest'
import {
  buildOverviewInsights,
  calculateDerivedUsageMetrics,
  getDateRangePreset,
  sumSessionMessageTokens,
} from '@/utils/adminMetrics'

describe('admin metrics helpers', () => {
  it('formats derived metrics and protects zero denominators', () => {
    expect(calculateDerivedUsageMetrics(null, null).llmErrorRate.display).toBe('-')

    const metrics = calculateDerivedUsageMetrics(
      {
        unique_users: 2,
        message_count: 10,
        assistant_message_count: 4,
        upload_count: 0,
        retrieval_count: 0,
        prompt_tokens: 20,
        completion_tokens: 30,
        embedding_tokens: 0,
        llm_request_count: 5,
        llm_error_count: 1,
      },
      {
        total: 1,
        average_rating: 4,
        rating_distribution: {},
        category_counts: {},
      },
    )

    expect(metrics.llmErrorRate.display).toBe('20.0%')
    expect(metrics.messagesPerUser.display).toBe('5.0')
    expect(metrics.feedbackCoverage.display).toBe('25.0%')
  })

  it('builds deterministic date presets', () => {
    const now = new Date('2026-07-20T10:00:00Z')

    expect(getDateRangePreset('last7', now)).toEqual({ from: '2026-07-14', to: '2026-07-20' })
    expect(getDateRangePreset('last30', now)).toEqual({ from: '2026-06-21', to: '2026-07-20' })
    expect(getDateRangePreset('month', now)).toEqual({ from: '2026-07-01', to: '2026-07-20' })
  })

  it('summarizes insight risk states and message tokens', () => {
    const metrics = calculateDerivedUsageMetrics(
      {
        unique_users: 1,
        message_count: 10,
        assistant_message_count: 10,
        upload_count: 0,
        retrieval_count: 0,
        prompt_tokens: 0,
        completion_tokens: 0,
        embedding_tokens: 0,
        llm_request_count: 100,
        llm_error_count: 8,
      },
      {
        total: 1,
        average_rating: null,
        rating_distribution: {},
        category_counts: {},
      },
    )

    expect(buildOverviewInsights(metrics).map((item) => item.tone)).toContain('risk')
    expect(
      sumSessionMessageTokens([
        {
          uuid: 'm1',
          role: 'user',
          content: 'Hi',
          user_email: null,
          model_name: null,
          prompt_tokens: 2,
          completion_tokens: 0,
          finish_reason: null,
          created_at: '2026-07-20T00:00:00Z',
        },
        {
          uuid: 'm2',
          role: 'assistant',
          content: 'Hello',
          user_email: null,
          model_name: 'test',
          prompt_tokens: 0,
          completion_tokens: 3,
          finish_reason: 'stop',
          created_at: '2026-07-20T00:00:01Z',
        },
      ]),
    ).toEqual({ promptTokens: 2, completionTokens: 3, totalTokens: 5 })
  })
})
