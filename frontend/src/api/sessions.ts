import { request } from '@/api/client'
import type {
  CreateSessionRequest,
  SessionDetailPayload,
  SessionListPayload,
  SessionPayload,
  SessionSummary,
} from '@/types/chat'

export function listSessions(limit = 100, offset = 0): Promise<SessionListPayload> {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  })
  return request<SessionListPayload>(`/sessions?${params.toString()}`)
}

export async function createSession(input: CreateSessionRequest): Promise<SessionSummary> {
  const payload = await request<SessionPayload>('/sessions', {
    method: 'POST',
    body: JSON.stringify(input),
  })
  return payload.session
}

export function getSessionDetail(sessionUuid: string): Promise<SessionDetailPayload> {
  return request<SessionDetailPayload>(`/sessions/${encodeURIComponent(sessionUuid)}`)
}

export function deleteSession(sessionUuid: string): Promise<null> {
  return request<null>(`/sessions/${encodeURIComponent(sessionUuid)}/archive`, {
    method: 'POST',
  })
}

export async function updateSession(sessionUuid: string, title: string): Promise<SessionSummary> {
  const payload = await request<SessionPayload>(`/sessions/${encodeURIComponent(sessionUuid)}`, {
    method: 'PUT',
    body: JSON.stringify({ title, channel: 'web' }),
  })
  return payload.session
}
