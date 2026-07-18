<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'
import ParticlesBg from '@/components/shared/ParticlesBg.vue'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const toastStore = useToastStore()

const email = ref('')
const password = ref('')
const fullName = ref('')
const isSubmitting = ref(false)
const validationError = ref<string | null>(null)

const emailId = 'register-email'
const passwordId = 'register-password'
const fullNameId = 'register-full-name'

const canSubmit = computed(() => !isSubmitting.value)

function resolveRedirect(): string {
  const redirect = route.query.redirect
  if (typeof redirect !== 'string') return '/chat'
  if (!redirect.startsWith('/') || redirect.startsWith('//')) return '/chat'
  return redirect
}

function validate(): boolean {
  const normalizedEmail = email.value.trim()
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizedEmail)) {
    validationError.value = '请输入有效的邮箱地址。'
    return false
  }
  if (password.value.length < 8 || password.value.length > 128) {
    validationError.value = '密码长度需为 8 到 128 个字符。'
    return false
  }
  validationError.value = null
  email.value = normalizedEmail
  return true
}

async function submitRegister(): Promise<void> {
  if (isSubmitting.value || !validate()) return

  isSubmitting.value = true
  try {
    await authStore.register({
      email: email.value,
      password: password.value,
      full_name: fullName.value.trim() || null,
    })
    toastStore.success('注册成功')
    await router.replace(resolveRedirect())
  } catch (error) {
    if (error instanceof ApiError) {
      toastStore.error(error.message)
    } else {
      toastStore.error('注册失败，请稍后重试。')
    }
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <main class="register-page">
    <ParticlesBg color="#0b7285" :quantity="44" />
    <section class="auth-shell">
      <div class="brand-panel">
        <p class="eyebrow">知识驱动的客服系统</p>
        <h1>创建工作台账号</h1>
        <p class="brand-copy">
          注册后即可开始管理知识文档，并使用带引用的 AI 客服会话。
        </p>
        <div class="trust-strip" aria-label="核心能力">
          <span>知识上传</span>
          <span>SSE 流式响应</span>
          <span>用量统计</span>
        </div>
      </div>

      <form
        class="register-panel"
        novalidate
        @submit.prevent="submitRegister"
      >
        <div class="form-head">
          <h2>注册账号</h2>
          <p>填写邮箱和密码，显示名称可稍后再补充。</p>
        </div>

        <p
          v-if="validationError"
          class="form-alert"
          role="alert"
        >
          {{ validationError }}
        </p>

        <label :for="emailId">邮箱</label>
        <input
          :id="emailId"
          v-model="email"
          type="email"
          autocomplete="email"
          placeholder="agent@example.com"
          :disabled="isSubmitting"
          required
        >

        <label :for="fullNameId">显示名称（选填）</label>
        <input
          :id="fullNameId"
          v-model="fullName"
          type="text"
          autocomplete="name"
          placeholder="例如：客服一组"
          maxlength="128"
          :disabled="isSubmitting"
        >

        <label :for="passwordId">密码</label>
        <input
          :id="passwordId"
          v-model="password"
          type="password"
          autocomplete="new-password"
          placeholder="至少 8 位字符"
          minlength="8"
          maxlength="128"
          :disabled="isSubmitting"
          required
        >

        <button
          type="submit"
          :disabled="!canSubmit"
        >
          {{ isSubmitting ? '正在注册...' : '创建账号' }}
        </button>

        <p class="switch-link">
          已有账号？
          <RouterLink to="/login">
            去登录
          </RouterLink>
        </p>
      </form>
    </section>
  </main>
</template>

<style scoped>
.register-page {
  display: grid;
  min-height: 100dvh;
  padding: var(--space-4);
  place-items: center;
  background:
    radial-gradient(circle at 10% 20%, rgb(8 126 139 / 10%), transparent 28rem),
    var(--color-canvas);
}

.auth-shell {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(360px, 420px);
  width: min(100%, 920px);
  overflow: hidden;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  box-shadow: 0 24px 80px rgb(15 23 42 / 10%);
}

.brand-panel {
  display: grid;
  align-content: center;
  gap: var(--space-4);
  min-height: 560px;
  padding: var(--space-8);
  background:
    linear-gradient(135deg, rgb(8 126 139 / 12%), transparent 42%),
    #10242b;
  color: white;
}

.eyebrow,
.brand-copy,
.form-head p,
.switch-link {
  margin: 0;
}

.eyebrow {
  color: #8edce6;
  font-size: 0.78rem;
  font-weight: 700;
}

.brand-panel h1 {
  max-width: 10ch;
  margin: 0;
  font-size: clamp(2.1rem, 5vw, 3.4rem);
  line-height: 1.02;
}

.brand-copy {
  max-width: 25rem;
  color: rgb(255 255 255 / 78%);
  line-height: 1.7;
}

.trust-strip {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
  margin-top: var(--space-4);
}

.trust-strip span {
  padding: 6px 10px;
  border: 1px solid rgb(255 255 255 / 18%);
  border-radius: var(--radius-sm);
  color: rgb(255 255 255 / 82%);
  font-size: 0.8rem;
}

.register-panel {
  display: grid;
  gap: var(--space-3);
  align-content: center;
  padding: var(--space-8);
  background: var(--color-surface);
}

.form-head {
  display: grid;
  gap: var(--space-1);
  margin-bottom: var(--space-2);
}

h2 {
  margin: 0;
  font-size: 1.35rem;
}

.form-head p {
  color: var(--color-text-muted);
  font-size: 0.9rem;
}

label {
  font-weight: 600;
}

input {
  min-height: 44px;
  padding: 0 var(--space-3);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  font: inherit;
}

button {
  min-height: 44px;
  margin-top: var(--space-2);
  border: 0;
  border-radius: var(--radius-sm);
  background: var(--color-action);
  color: white;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}

button:disabled,
input:disabled {
  cursor: not-allowed;
  opacity: 0.68;
}

.form-alert {
  margin: 0 0 var(--space-1);
  padding: var(--space-2) var(--space-3);
  border: 1px solid color-mix(in srgb, var(--color-danger) 25%, transparent);
  border-radius: var(--radius-sm);
  background: color-mix(in srgb, var(--color-danger) 8%, transparent);
  color: var(--color-danger);
}

.switch-link {
  margin: var(--space-2) 0 0;
  text-align: center;
  font-size: 0.875rem;
  color: var(--color-text-muted);
}

.switch-link a {
  color: var(--color-action);
}

@media (max-width: 760px) {
  .auth-shell {
    grid-template-columns: 1fr;
  }

  .brand-panel {
    min-height: auto;
    padding: var(--space-6);
  }

  .brand-panel h1 {
    max-width: none;
    font-size: 2rem;
  }

  .register-panel {
    padding: var(--space-6);
  }
}
</style>
