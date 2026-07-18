import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { setAccessTokenProvider, setUnauthorizedHandler } from '@/api/client'
import { login as loginApi, logout as logoutApi, register as registerApi, type LoginCredentials, type RegisterInput } from '@/api/auth'
import type { UserProfile } from '@/types/auth'

export const AUTH_STORAGE_KEY = 'acs.auth'

interface StoredAuthState {
  accessToken: string
  user: UserProfile
}

function isStoredAuthState(value: unknown): value is StoredAuthState {
  if (typeof value !== 'object' || value === null) {
    return false
  }

  const candidate = value as Record<string, unknown>
  return (
    typeof candidate.accessToken === 'string' &&
    typeof candidate.user === 'object' &&
    candidate.user !== null
  )
}

export const useAuthStore = defineStore('auth', () => {
  const accessToken = ref<string | null>(null)
  const user = ref<UserProfile | null>(null)
  const isAuthenticated = computed(() => Boolean(accessToken.value))

  function persist(): void {
    if (!accessToken.value || !user.value) {
      localStorage.removeItem(AUTH_STORAGE_KEY)
      return
    }
    localStorage.setItem(
      AUTH_STORAGE_KEY,
      JSON.stringify({ accessToken: accessToken.value, user: user.value }),
    )
  }

  function restore(state: StoredAuthState): void {
    accessToken.value = state.accessToken
    user.value = state.user
    persist()
  }

  function clear(): void {
    accessToken.value = null
    user.value = null
    localStorage.removeItem(AUTH_STORAGE_KEY)
  }

  function hydrate(): void {
    const raw = localStorage.getItem(AUTH_STORAGE_KEY)
    if (!raw) {
      return
    }

    try {
      const parsed = JSON.parse(raw) as unknown
      if (!isStoredAuthState(parsed)) {
        clear()
        return
      }
      accessToken.value = parsed.accessToken
      user.value = parsed.user
    } catch {
      clear()
    }
  }

  async function loginUser(credentials: LoginCredentials): Promise<void> {
    const payload = await loginApi(credentials)
    accessToken.value = payload.access_token
    user.value = payload.user
    persist()
  }

  async function registerUser(input: RegisterInput): Promise<void> {
    const payload = await registerApi(input)
    accessToken.value = payload.access_token
    user.value = payload.user
    persist()
  }

  async function logoutUser(): Promise<void> {
    try {
      await logoutApi()
    } catch {
      // Logout is best effort because JWT invalidation is local for this UI.
    } finally {
      clear()
    }
  }

  function installTransport(onUnauthorized?: () => void): void {
    setAccessTokenProvider(() => accessToken.value)
    setUnauthorizedHandler(() => {
      clear()
      onUnauthorized?.()
    })
  }

  return {
    accessToken,
    user,
    isAuthenticated,
    login: loginUser,
    register: registerUser,
    logout: logoutUser,
    clear,
    hydrate,
    restore,
    installTransport,
  }
})

export function installAuthTransport(onUnauthorized?: () => void): void {
  const authStore = useAuthStore()
  authStore.installTransport(onUnauthorized)
}
