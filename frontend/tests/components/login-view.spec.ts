import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import LoginView from '@/views/LoginView.vue'
import { useAuthStore } from '@/stores/auth'
import { ApiError } from '@/api/client'

describe('LoginView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
  })

  function mountLogin(query = {}) {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/login', component: LoginView },
        { path: '/chat', component: { template: '<div>chat</div>' } },
      ],
    })
    router.push({ path: '/login', query })
    const wrapper = mount(LoginView, {
      global: {
        plugins: [router],
      },
    })
    return { wrapper, router, store: useAuthStore() }
  }

  it('does not call the store when form input is invalid', async () => {
    const { wrapper, store } = mountLogin()
    const loginSpy = vi.spyOn(store, 'login')

    await wrapper.get('form').trigger('submit')

    expect(loginSpy).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('Enter a valid email address.')
  })

  it('disables repeat submission while login is pending', async () => {
    const { wrapper, store } = mountLogin()
    vi.spyOn(store, 'login').mockImplementation(() => new Promise(() => {}))
    await wrapper.get('input[type="email"]').setValue('agent@example.com')
    await wrapper.get('input[type="password"]').setValue('password123')

    await wrapper.get('form').trigger('submit')

    expect(wrapper.get('button[type="submit"]').attributes('disabled')).toBeDefined()
  })

  it('shows API errors with trace details', async () => {
    const { wrapper, store } = mountLogin()
    vi.spyOn(store, 'login').mockRejectedValue(
      new ApiError('Sign in failed.', 401, 'AUTHENTICATION_REQUIRED', 'trace-401'),
    )
    await wrapper.get('input[type="email"]').setValue('agent@example.com')
    await wrapper.get('input[type="password"]').setValue('password123')

    await wrapper.get('form').trigger('submit')

    expect(wrapper.text()).toContain('Sign in failed.')
    expect(wrapper.text()).toContain('trace-401')
  })

  it('redirects only to local redirect targets after successful login', async () => {
    const { wrapper, router, store } = mountLogin({ redirect: 'https://evil.example/phish' })
    vi.spyOn(store, 'login').mockResolvedValue()
    await wrapper.get('input[type="email"]').setValue('agent@example.com')
    await wrapper.get('input[type="password"]').setValue('password123')

    await wrapper.get('form').trigger('submit')
    await router.isReady()

    expect(router.currentRoute.value.fullPath).toBe('/chat')
  })
})
