import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import type { UserProfile } from '@/types/auth'
import { AUTH_STORAGE_KEY, useAuthStore } from '@/stores/auth'
import { login as loginApi, logout as logoutApi } from '@/api/auth'
import { request } from '@/api/client'

vi.mock('@/api/auth', () => ({
  login: vi.fn(),
  logout: vi.fn(),
}))

const user: UserProfile = {
  uuid: 'user-1',
  email: 'agent@example.com',
  full_name: 'Agent Example',
  role: 'customer',
  status: 'active',
  last_login_at: null,
  created_at: '2026-07-18T00:00:00Z',
}

const loginMock = vi.mocked(loginApi)
const logoutMock = vi.mocked(logoutApi)

describe('auth store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
    loginMock.mockReset()
    logoutMock.mockReset()
  })

  it('hydrates stored credentials', () => {
    localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify({ accessToken: 'jwt', user }))

    const store = useAuthStore()
    store.hydrate()

    expect(store.accessToken).toBe('jwt')
    expect(store.user).toEqual(user)
    expect(store.isAuthenticated).toBe(true)
  })

  it('rejects corrupt persisted JSON by removing it', () => {
    localStorage.setItem(AUTH_STORAGE_KEY, '{broken')

    const store = useAuthStore()
    store.hydrate()

    expect(store.accessToken).toBeNull()
    expect(localStorage.getItem(AUTH_STORAGE_KEY)).toBeNull()
  })

  it('persists only the access token and returned user', async () => {
    loginMock.mockResolvedValue({ access_token: 'jwt', token_type: 'bearer', expires_in: 3600, user })
    const store = useAuthStore()

    await store.login({ email: 'agent@example.com', password: 'password123' })

    expect(store.isAuthenticated).toBe(true)
    expect(JSON.parse(localStorage.getItem(AUTH_STORAGE_KEY)!)).toEqual({ accessToken: 'jwt', user })
  })

  it('clears local credentials even when remote logout fails', async () => {
    logoutMock.mockRejectedValue(new Error('offline'))
    const store = useAuthStore()
    store.restore({ accessToken: 'jwt', user })

    await store.logout()

    expect(store.accessToken).toBeNull()
    expect(localStorage.getItem(AUTH_STORAGE_KEY)).toBeNull()
  })

  it('clears credentials when forced unauthorized', () => {
    const store = useAuthStore()
    store.restore({ accessToken: 'jwt', user })

    store.clear()

    expect(store.isAuthenticated).toBe(false)
    expect(localStorage.getItem(AUTH_STORAGE_KEY)).toBeNull()
  })

  it('clears credentials and invokes navigation callback on API 401', async () => {
    const store = useAuthStore()
    const navigate = vi.fn()
    store.restore({ accessToken: 'jwt', user })
    store.installTransport(navigate)
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            success: false,
            code: 'AUTHENTICATION_REQUIRED',
            message: 'Sign in.',
            data: null,
            trace_id: 'trace-401',
          }),
          { status: 401, headers: { 'Content-Type': 'application/json' } },
        ),
      ),
    )

    await expect(request('/sessions')).rejects.toMatchObject({ status: 401 })

    expect(store.isAuthenticated).toBe(false)
    expect(navigate).toHaveBeenCalledOnce()
  })
})
