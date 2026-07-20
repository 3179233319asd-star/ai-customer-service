import { request } from '@/api/client'
import type {
  KnowledgeDocumentListPayload,
  KnowledgeDocumentPayload,
  KnowledgeDocumentStatus,
  KnowledgeBaseListPayload,
  KnowledgeBasePayload,
} from '@/types/api'

export function listDocuments(offset = 0, limit = 20): Promise<KnowledgeDocumentListPayload> {
  const params = new URLSearchParams({
    offset: String(offset),
    limit: String(limit),
  })
  return request<KnowledgeDocumentListPayload>(`/knowledge/documents?${params.toString()}`)
}

export function getDocument(documentUuid: string): Promise<KnowledgeDocumentPayload> {
  return request<KnowledgeDocumentPayload>(`/knowledge/documents/${encodeURIComponent(documentUuid)}`)
}

export function getDocumentStatus(documentUuid: string): Promise<KnowledgeDocumentStatus> {
  return request<KnowledgeDocumentStatus>(`/knowledge/documents/${encodeURIComponent(documentUuid)}/status`)
}

export async function uploadDocument(file: File, kbUuid?: string | null): Promise<KnowledgeDocumentPayload> {
  const formData = new FormData()
  formData.append('file', file)
  if (kbUuid) {
    formData.append('knowledge_base_uuid', kbUuid)
  }
  return request<KnowledgeDocumentPayload>('/knowledge/documents', {
    method: 'POST',
    body: formData,
  })
}

export async function deleteDocument(documentUuid: string): Promise<KnowledgeDocumentPayload> {
  return request<KnowledgeDocumentPayload>(`/knowledge/documents/${encodeURIComponent(documentUuid)}`, {
    method: 'DELETE',
  })
}

// Knowledge base APIs

export function listKnowledgeBases(offset = 0, limit = 50): Promise<KnowledgeBaseListPayload> {
  const params = new URLSearchParams({ offset: String(offset), limit: String(limit) })
  return request<KnowledgeBaseListPayload>(`/knowledge-bases?${params.toString()}`)
}

export function repairKnowledgeBaseCounts(): Promise<KnowledgeBaseListPayload> {
  return request<KnowledgeBaseListPayload>('/knowledge-bases/repair-counts', { method: 'POST' })
}

export function getKnowledgeBase(kbUuid: string): Promise<KnowledgeBasePayload> {
  return request<KnowledgeBasePayload>(`/knowledge-bases/${encodeURIComponent(kbUuid)}`)
}

export async function createKnowledgeBase(name: string, description?: string): Promise<KnowledgeBasePayload> {
  return request<KnowledgeBasePayload>('/knowledge-bases', {
    method: 'POST',
    body: JSON.stringify({ name, description }),
  })
}

export async function updateKnowledgeBase(kbUuid: string, data: { name?: string; description?: string }): Promise<KnowledgeBasePayload> {
  return request<KnowledgeBasePayload>(`/knowledge-bases/${encodeURIComponent(kbUuid)}`, {
    method: 'PUT',
    body: JSON.stringify(data),
  })
}

export async function deleteKnowledgeBase(kbUuid: string): Promise<KnowledgeBasePayload> {
  return request<KnowledgeBasePayload>(`/knowledge-bases/${encodeURIComponent(kbUuid)}`, {
    method: 'DELETE',
  })
}
