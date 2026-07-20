export interface AdminSessionOwner {
  uuid: string
  email: string
  full_name: string | null
}

export interface AdminSessionSummary {
  uuid: string
  title: string | null
  channel: string
  status: string
  message_count: number
  feedback_count: number
  average_rating: number | null
  helpful_count: number
  not_helpful_count: number
  owner: AdminSessionOwner
  last_message_at: string | null
  created_at: string
  updated_at: string
}

export interface AdminSessionListPayload {
  sessions: AdminSessionSummary[]
  total: number
  limit: number
  offset: number
}

export interface AdminSessionListParams {
  offset?: number
  limit?: number
  q?: string
  status?: string
  minRating?: number
  sort?: string
  order?: 'asc' | 'desc'
}

export interface AdminMessageItem {
  uuid: string
  role: string
  content: string
  user_email: string | null
  model_name: string | null
  prompt_tokens: number
  completion_tokens: number
  finish_reason: string | null
  created_at: string
}

export interface AdminSessionDetailPayload {
  session: AdminSessionSummary
  messages: AdminMessageItem[]
}

export interface AdminFeedbackStats {
  total: number
  average_rating: number | null
  rating_distribution: Record<string, number>
  category_counts: Record<string, number>
}

export interface AdminUsageStats {
  unique_users: number
  message_count: number
  assistant_message_count: number
  upload_count: number
  retrieval_count: number
  prompt_tokens: number
  completion_tokens: number
  embedding_tokens: number
  llm_request_count: number
  llm_error_count: number
}

export interface AdminDailyUsagePoint {
  usage_date: string
  message_count: number
  assistant_message_count: number
  llm_request_count: number
  llm_error_count: number
  unique_users: number
}

export interface AdminDailyUsageResponse {
  daily: AdminDailyUsagePoint[]
}
