export type CitationMetadata = Record<string, unknown>

export interface RetrievalSnapshot {
  query: string
  top_k: number
  similarity_threshold: number
  candidates_considered: number
  returned_count: number
  embedding_model: string
  vector_collection: string
}

export interface Citation extends CitationMetadata {
  citation_id: string
  document_uuid: string
  chunk_uuid: string
  original_filename: string
  chunk_index: number
  vector_id: string
  page_number: number | null
  section_title: string | null
  rank: number
  score: number
}

export interface CreateSessionRequest {
  title: string | null
  channel: 'web' | 'api' | 'admin' | 'integration'
}

export interface AppendMessageRequest {
  role: 'user'
  content: string
}

export interface ChatRequest {
  content: string
}

export interface SessionSummary {
  uuid: string
  title: string | null
  channel: string
  status: string
  message_count: number
  last_message_at: string | null
  created_at: string
  updated_at: string
}

export interface MessageResponse {
  uuid: string
  role: string
  content: string
  user_uuid: string | null
  parent_message_uuid: string | null
  model_name: string | null
  prompt_tokens: number
  completion_tokens: number
  latency_ms: number | null
  finish_reason: string | null
  citations: Citation[] | null
  created_at: string
}

export type Message = MessageResponse

export interface SessionPayload {
  session: SessionSummary
}

export interface SessionListPayload {
  sessions: SessionSummary[]
  total: number
  limit: number
  offset: number
}

export interface SessionDetailPayload {
  session: SessionSummary
  messages: MessageResponse[]
}

export interface MessagePayload {
  message: MessageResponse
}

export interface ChatTurnResponse {
  user_message: MessageResponse
  assistant_message: MessageResponse
}

export interface ChatTurnPayload {
  turn: ChatTurnResponse
}

export type FeedbackCategory =
  | 'helpful'
  | 'not_helpful'
  | 'incorrect'
  | 'unsafe'
  | 'missing_citation'
  | 'other'

export interface CreateFeedbackRequest {
  rating: number
  category: FeedbackCategory
  comment: string | null
  citation_id: string | null
}

export type CreateFeedbackInput = CreateFeedbackRequest

export interface FeedbackResponse {
  uuid: string
  message_uuid: string
  rating: number
  category: string
  comment: string | null
  citation_id: string | null
  citation_snapshot: CitationMetadata | null
  created_at: string
}

export type Feedback = FeedbackResponse

export interface FeedbackPayload {
  feedback: FeedbackResponse
}

export interface StreamMetadataEvent {
  retry: number
  user_message_uuid: string
  model_name: string
  citations: Citation[]
  retrieval_snapshot: RetrievalSnapshot
}

export interface StreamDeltaEvent {
  content: string
}

export interface StreamDoneEvent {
  assistant_message_uuid: string
  model_name: string
  prompt_tokens: number
  completion_tokens: number
  finish_reason: string | null
  citations: Citation[]
  retrieval_snapshot: RetrievalSnapshot
  suggestions: string[]
}

export interface StreamHeartbeatEvent {
  interval_seconds: number
}

export interface StreamErrorEvent {
  code: string
  message: string
}

export type ChatStreamEvent =
  | { event: 'metadata'; data: StreamMetadataEvent }
  | { event: 'delta'; data: StreamDeltaEvent }
  | { event: 'heartbeat'; data: StreamHeartbeatEvent }
  | { event: 'done'; data: StreamDoneEvent }
  | { event: 'error'; data: StreamErrorEvent }
