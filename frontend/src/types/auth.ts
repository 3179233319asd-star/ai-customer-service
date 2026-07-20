export interface RegisterRequest {
  email: string
  password: string
  full_name: string | null
}

export interface LoginRequest {
  email: string
  password: string
}

export interface UserProfile {
  uuid: string
  email: string
  full_name: string | null
  role: string
  status: string
  last_login_at: string | null
  created_at: string
}

export interface AuthTokenResponse {
  access_token: string
  token_type: string
  expires_in: number
  user: UserProfile
}

export type AuthTokenPayload = AuthTokenResponse

export interface ProfileResponse {
  user: UserProfile
}

export interface LogoutResponse {
  revoked: boolean
  message: string
}

export type LogoutPayload = LogoutResponse

export interface DailyUsage {
  usage_date: string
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

export interface DailyUsagePayload {
  usage: DailyUsage
}
