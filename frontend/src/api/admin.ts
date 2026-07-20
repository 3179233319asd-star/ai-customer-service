import { buildUrl, getAccessToken } from '@/api/client'
import { request } from '@/api/client'
import type {
  AdminDailyUsageResponse,
  AdminFeedbackStats,
  AdminSessionDetailPayload,
  AdminSessionListParams,
  AdminSessionListPayload,
  AdminUsageStats,
} from '@/types/admin'

export function listSessions(params?: AdminSessionListParams): Promise<AdminSessionListPayload>
export function listSessions(offset?: number, limit?: number): Promise<AdminSessionListPayload>
export function listSessions(
  paramsOrOffset: AdminSessionListParams | number = {},
  legacyLimit = 20,
): Promise<AdminSessionListPayload> {
  const options =
    typeof paramsOrOffset === 'number'
      ? { offset: paramsOrOffset, limit: legacyLimit }
      : paramsOrOffset
  const params = new URLSearchParams({
    offset: String(options.offset ?? 0),
    limit: String(options.limit ?? 20),
  })
  if (options.q?.trim()) params.set('q', options.q.trim())
  if (options.status) params.set('status', options.status)
  if (options.minRating) params.set('min_rating', String(options.minRating))
  if (options.sort) params.set('sort', options.sort)
  if (options.order) params.set('order', options.order)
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

export function getDailyUsage(fromDate?: string, toDate?: string): Promise<AdminDailyUsageResponse> {
  const params = new URLSearchParams()
  if (fromDate) params.set('from_date', fromDate)
  if (toDate) params.set('to_date', toDate)
  const qs = params.toString()
  return request<AdminDailyUsageResponse>(`/admin/usage/daily${qs ? `?${qs}` : ''}`)
}

export async function exportSessionsCsv(): Promise<void> {
  const headers = new Headers()
  const token = getAccessToken()
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  const response = await fetch(buildUrl('/admin/sessions/export'), { headers })

  if (!response.ok) {
    throw new Error('导出失败，请稍后重试。')
  }

  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `会话记录_${new Date().toISOString().slice(0, 10)}.csv`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}
