<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Mail, Lock, User, Loader, Sparkles, ChevronRight } from 'lucide-vue-next'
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
  <main class="auth-page">
    <ParticlesBg color="#6366f1" :quantity="40" />

    <!-- Brand Side -->
    <aside class="brand-side">
      <div class="brand-content">
        <div class="brand-logo">
          <Sparkles :size="36" aria-hidden="true" />
        </div>
        <h1>智能客服系统</h1>
        <p class="brand-desc">
          基于大语言模型的企业级 AI 客服平台，<br>
          注册即享智能知识检索与 RAG 问答体验。
        </p>
        <div class="brand-features">
          <span class="feature-tag">RAG 检索增强</span>
          <span class="feature-tag">流式对话</span>
          <span class="feature-tag">知识库管理</span>
          <span class="feature-tag">智能意图识别</span>
        </div>
      </div>
    </aside>

    <!-- Form Side -->
    <section class="form-side">
      <div class="form-wrapper">
        <div class="form-header">
          <h2>创建账号</h2>
          <p>注册后即可开始使用智能客服</p>
        </div>

        <form
          class="auth-form"
          novalidate
          @submit.prevent="submitRegister"
        >
          <p
            v-if="validationError"
            class="form-alert"
            role="alert"
          >
            {{ validationError }}
          </p>

          <div class="input-group">
            <User :size="18" class="input-icon" aria-hidden="true" />
            <input
              id="register-full-name"
              v-model="fullName"
              type="text"
              autocomplete="name"
              placeholder="显示名称（选填）"
              maxlength="128"
              :disabled="isSubmitting"
            >
          </div>

          <div class="input-group">
            <Mail :size="18" class="input-icon" aria-hidden="true" />
            <input
              id="register-email"
              v-model="email"
              type="email"
              autocomplete="email"
              placeholder="请输入邮箱"
              :disabled="isSubmitting"
              required
            >
          </div>

          <div class="input-group">
            <Lock :size="18" class="input-icon" aria-hidden="true" />
            <input
              id="register-password"
              v-model="password"
              type="password"
              autocomplete="new-password"
              placeholder="请输入密码（至少8位）"
              minlength="8"
              maxlength="128"
              :disabled="isSubmitting"
              required
            >
          </div>

          <button
            type="submit"
            class="submit-btn"
            :disabled="!canSubmit"
          >
            <Loader v-if="isSubmitting" :size="18" class="spin" aria-hidden="true" />
            <span>{{ isSubmitting ? '注册中...' : '注册' }}</span>
            <ChevronRight v-if="!isSubmitting" :size="18" aria-hidden="true" />
          </button>

          <p class="switch-link">
            已有账号？
            <RouterLink to="/login">去登录</RouterLink>
          </p>
        </form>
      </div>
    </section>
  </main>
</template>

<style scoped>
.auth-page {
  display: grid;
  grid-template-columns: 1fr 1fr;
  min-height: 100dvh;
  overflow: hidden;
}

/* ── Brand Side ── */
.brand-side {
  display: grid;
  place-items: center;
  padding: var(--space-8);
  background: linear-gradient(160deg, #0f172a 0%, #1e1b4b 50%, #172554 100%);
  position: relative;
  overflow: hidden;
}

.brand-side::before {
  content: '';
  position: absolute;
  inset: 0;
  background:
    radial-gradient(ellipse 80% 60% at 30% 20%, rgb(99 102 241 / 12%), transparent),
    radial-gradient(ellipse 60% 80% at 80% 70%, rgb(139 92 246 / 8%), transparent);
}

.brand-content {
  position: relative;
  z-index: 1;
  max-width: 420px;
}

.brand-logo {
  width: 64px;
  height: 64px;
  border-radius: 18px;
  background: linear-gradient(135deg, #6366f1, #8b5cf6);
  display: grid;
  place-items: center;
  color: #fff;
  margin-bottom: var(--space-6);
  box-shadow: 0 8px 32px rgb(99 102 241 / 35%);
}

.brand-content h1 {
  margin: 0 0 var(--space-3);
  font-size: 1.75rem;
  font-weight: 800;
  color: #fff;
  letter-spacing: -0.5px;
}

.brand-desc {
  margin: 0 0 var(--space-6);
  color: rgb(148 163 184);
  font-size: 0.9375rem;
  line-height: 1.7;
}

.brand-features {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.feature-tag {
  padding: 5px 14px;
  border: 1px solid rgb(51 65 85);
  border-radius: 20px;
  font-size: 0.8rem;
  color: rgb(203 213 225);
  background: rgb(30 41 59 / 60%);
  backdrop-filter: blur(4px);
}

/* ── Form Side ── */
.form-side {
  display: grid;
  place-items: center;
  padding: var(--space-6);
  background: var(--color-canvas);
  position: relative;
  z-index: 1;
}

.form-wrapper {
  width: min(100%, 400px);
}

.form-header {
  margin-bottom: var(--space-6);
}

.form-header h2 {
  margin: 0 0 var(--space-1);
  font-size: 1.5rem;
  font-weight: 700;
  color: var(--color-text);
}

.form-header p {
  margin: 0;
  color: var(--color-text-muted);
  font-size: 0.9rem;
}

.auth-form {
  display: grid;
  gap: var(--space-4);
}

.form-alert {
  margin: 0;
  padding: var(--space-3);
  border: 1px solid color-mix(in srgb, var(--color-danger) 30%, transparent);
  border-radius: var(--radius-sm);
  background: color-mix(in srgb, var(--color-danger) 8%, transparent);
  color: var(--color-danger);
  font-size: 0.875rem;
}

.input-group {
  position: relative;
  display: flex;
  align-items: center;
}

.input-icon {
  position: absolute;
  left: 13px;
  color: var(--color-text-muted);
  pointer-events: none;
}

.input-group input {
  width: 100%;
  min-height: 48px;
  padding: 0 var(--space-4) 0 42px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-text);
  font: inherit;
  font-size: 0.9375rem;
  transition: border-color 150ms, box-shadow 150ms;
}

.input-group input:focus {
  outline: none;
  border-color: #6366f1;
  box-shadow: 0 0 0 3px rgb(99 102 241 / 15%);
}

.input-group input:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.submit-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
  min-height: 48px;
  border: 0;
  border-radius: var(--radius-sm);
  background: linear-gradient(135deg, #6366f1, #8b5cf6);
  color: #fff;
  font: inherit;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
  transition: opacity 150ms, transform 100ms;
}

.submit-btn:disabled {
  cursor: not-allowed;
  opacity: 0.65;
}

.submit-btn:not(:disabled):hover {
  opacity: 0.92;
}

.submit-btn:not(:disabled):active {
  transform: scale(0.98);
}

.switch-link {
  margin: 0;
  text-align: center;
  font-size: 0.875rem;
  color: var(--color-text-muted);
}

.switch-link a {
  color: #6366f1;
  font-weight: 600;
  text-decoration: none;
}

.switch-link a:hover {
  text-decoration: underline;
}

.spin {
  animation: spin 0.9s linear infinite;
}

@keyframes spin { to { transform: rotate(360deg); } }

/* ── Responsive ── */
@media (max-width: 767px) {
  .auth-page {
    grid-template-columns: 1fr;
  }

  .brand-side {
    padding: var(--space-6);
    min-height: auto;
  }

  .brand-logo {
    width: 48px;
    height: 48px;
    border-radius: 14px;
    margin-bottom: var(--space-3);
  }

  .brand-content h1 {
    font-size: 1.25rem;
  }

  .brand-desc {
    font-size: 0.85rem;
  }

  .form-side {
    padding: var(--space-4);
  }
}
</style>
