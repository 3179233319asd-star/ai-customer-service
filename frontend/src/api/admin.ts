import { request } from '@/api/client'
import type {
  AdminFeedbackStats,
  AdminSessionDetailPayload,
  AdminSessionListPayload,
  AdminUsageStats,
} from '@/types/admin'

export function listSessions(offset = 0, limit = 20): Promise<AdminSessionListPayload> {
  const params = new URLSearchParams({
    offset: String(offset),
    limit: String(limit),
  })
  return request<AdminSessionListPayload>(`/admin/sessions?${params.toString()}`)
}

export function getSessionDetail(sessionUuid: string): Promise<AdminSessionDetailPayload> {
  return request<AdminSessionDetailPayload>(`/admin/sessions/${encodeURIComponent(sessionUuid)}`)
}

export function getFeedbackStats(): Promise<AdminFeedbackStats> {
  return request<AdminFeedbackStats>('/admin/feedback/stats')
}

export function getUsageStats(fromDate?: string, toDate?: string): Promise<AdminUsageStats> {
  const params = new URLSearchParams()
  if (fromDate) params.set('from_date', fromDate)
  if (toDate) params.set('to_date', toDate)
  const qs = params.toString()
  return request<AdminUsageStats>(`/admin/usage${qs ? `?${qs}` : ''}`)
}
