export interface ApiResponse<T> {
  success: boolean
  code: string
  message: string
  data: T | null
  trace_id: string | null
}

export interface KnowledgeChunk {
  uuid: string
  chunk_index: number
  content: string
  content_hash: string
  token_count: number
  page_number: number | null
  section_title: string | null
  vector_collection: string
  vector_id: string
  created_at: string
}

export interface KnowledgeDocument {
  uuid: string
  original_filename: string
  stored_filename: string
  file_type: string
  mime_type: string
  storage_path: string
  file_size_bytes: number
  content_hash: string
  status: string
  chunk_count: number
  parser_version: string | null
  error_message: string | null
  created_at: string
  updated_at: string
  processed_at: string | null
  chunks: KnowledgeChunk[]
}

export interface KnowledgeDocumentSummary {
  uuid: string
  original_filename: string
  file_type: string
  mime_type: string
  file_size_bytes: number
  status: string
  chunk_count: number
  error_message: string | null
  created_at: string
  updated_at: string
  processed_at: string | null
}

export interface KnowledgeDocumentPayload {
  document: KnowledgeDocument
}

export interface KnowledgeDocumentListPayload {
  documents: KnowledgeDocumentSummary[]
  total: number
  limit: number
  offset: number
}

export interface KnowledgeDocumentStatus {
  uuid: string
  status: string
  chunk_count: number
  error_message: string | null
  created_at: string
  processed_at: string | null
}

export interface KnowledgeBaseResponse {
  uuid: string
  name: string
  description: string | null
  collection_name: string
  document_count: number
  created_at: string
  updated_at: string
}

export interface KnowledgeBasePayload {
  knowledge_base: KnowledgeBaseResponse
}

export interface KnowledgeBaseListPayload {
  knowledge_bases: KnowledgeBaseResponse[]
  total: number
  limit: number
  offset: number
}
