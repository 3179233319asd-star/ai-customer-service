import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { createApp } from 'vue'
import { createAppRouter } from '@/router'
import { AUTH_STORAGE_KEY, useAuthStore } from '@/stores/auth'

describe('router guards', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
  })

  async function mountRouterAt(path: string) {
    const pinia = createPinia()
    const router = createAppRouter()
    const app = createApp({ template: '<RouterView />' })
    app.use(pinia)
    app.use(router)
    await router.push(path)
    await router.isReady()
    return { router, store: useAuthStore() }
  }

  it('redirects guests from chat to login with a local redirect', async () => {
    const { router } = await mountRouterAt('/chat')

    expect(router.currentRoute.value.fullPath).toBe('/login?redirect=/chat')
  })

  it('redirects authenticated users away from login', async () => {
    localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify({
      accessToken: 'jwt',
      user: {
        uuid: 'user-1',
        email: 'agent@example.com',
        full_name: null,
        role: 'customer',
        status: 'active',
        last_login_at: null,
        created_at: '2026-07-18T00:00:00Z',
      },
    }))
    const { router } = await mountRouterAt('/login')

    expect(router.currentRoute.value.fullPath).toBe('/chat')
  })
})
