import { request } from '@/api/client'
import type {
  KnowledgeDocumentListPayload,
  KnowledgeDocumentPayload,
  KnowledgeDocumentStatus,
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

export async function uploadDocument(file: File): Promise<KnowledgeDocumentPayload> {
  const formData = new FormData()
  formData.append('file', file)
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
