import { request } from '@/api/client'
import type { AuthTokenPayload, LogoutPayload } from '@/types/auth'

export interface LoginCredentials {
  email: string
  password: string
}

export function login(credentials: LoginCredentials): Promise<AuthTokenPayload> {
  return request<AuthTokenPayload>('/auth/login', {
    method: 'POST',
    body: JSON.stringify(credentials),
  })
}

export function logout(): Promise<LogoutPayload> {
  return request<LogoutPayload>('/auth/logout', { method: 'POST' })
}
