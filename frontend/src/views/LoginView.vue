<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '@/api/client'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const email = ref('')
const password = ref('')
const isSubmitting = ref(false)
const validationError = ref<string | null>(null)
const apiError = ref<string | null>(null)
const traceId = ref<string | null>(null)

const emailId = 'login-email'
const passwordId = 'login-password'

const canSubmit = computed(() => !isSubmitting.value)

function resolveRedirect(): string {
  const redirect = route.query.redirect
  if (typeof redirect !== 'string') {
    return '/chat'
  }
  if (!redirect.startsWith('/') || redirect.startsWith('//')) {
    return '/chat'
  }
  return redirect
}

function validate(): boolean {
  apiError.value = null
  traceId.value = null
  const normalizedEmail = email.value.trim()
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizedEmail)) {
    validationError.value = 'Enter a valid email address.'
    return false
  }
  if (password.value.length < 8 || password.value.length > 128) {
    validationError.value = 'Password must be 8 to 128 characters.'
    return false
  }
  validationError.value = null
  email.value = normalizedEmail
  return true
}

async function submitLogin(): Promise<void> {
  if (isSubmitting.value || !validate()) {
    return
  }

  isSubmitting.value = true
  try {
    await authStore.login({ email: email.value, password: password.value })
    await router.replace(resolveRedirect())
  } catch (error) {
    if (error instanceof ApiError) {
      apiError.value = error.message
      traceId.value = error.traceId
    } else {
      apiError.value = 'Unable to sign in. Try again.'
      traceId.value = null
    }
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <main class="login-page">
    <form
      class="login-panel"
      novalidate
      @submit.prevent="submitLogin"
    >
      <h1>Sign in</h1>

      <p
        v-if="validationError"
        class="form-alert"
        role="alert"
      >
        {{ validationError }}
      </p>
      <p
        v-if="apiError"
        class="form-alert"
        role="alert"
      >
        {{ apiError }}
      </p>
      <p
        v-if="traceId"
        class="trace-text"
      >
        Trace ID: {{ traceId }}
      </p>

      <label :for="emailId">Email</label>
      <input
        :id="emailId"
        v-model="email"
        type="email"
        autocomplete="email"
        :disabled="isSubmitting"
        required
      >

      <label :for="passwordId">Password</label>
      <input
        :id="passwordId"
        v-model="password"
        type="password"
        autocomplete="current-password"
        minlength="8"
        maxlength="128"
        :disabled="isSubmitting"
        required
      >

      <button
        type="submit"
        :disabled="!canSubmit"
      >
        {{ isSubmitting ? 'Signing in' : 'Sign in' }}
      </button>
    </form>
  </main>
</template>

<style scoped>
.login-page {
  display: grid;
  min-height: 100dvh;
  padding: var(--space-6);
  place-items: center;
}

.login-panel {
  display: grid;
  width: min(100%, 420px);
  gap: var(--space-3);
  padding: var(--space-6);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-2);
  background: var(--color-surface);
}

h1 {
  margin: 0 0 var(--space-2);
  font-size: 1.5rem;
}

label {
  font-weight: 600;
}

input {
  min-height: 44px;
  padding: 0 var(--space-3);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-1);
  font: inherit;
}

button {
  min-height: 44px;
  border: 0;
  border-radius: var(--radius-1);
  background: var(--color-action);
  color: white;
  font: inherit;
  font-weight: 700;
}

button:disabled,
input:disabled {
  cursor: not-allowed;
  opacity: 0.68;
}

.form-alert {
  margin: 0;
  color: var(--color-danger);
}

.trace-text {
  margin: 0;
  color: var(--color-text-muted);
  font-size: 0.875rem;
}
</style>
