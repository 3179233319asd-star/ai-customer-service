<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const authStore = useAuthStore()

async function signOut(): Promise<void> {
  await authStore.logout()
  await router.replace('/login')
}
</script>

<template>
  <main class="chat-placeholder">
    <header>
      <h1>Customer support</h1>
      <button
        type="button"
        @click="signOut"
      >
        Sign out
      </button>
    </header>
  </main>
</template>

<style scoped>
.chat-placeholder {
  min-height: 100dvh;
  padding: var(--space-6);
  background: var(--color-canvas);
}

header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
}

h1 {
  margin: 0;
  font-size: 1.5rem;
}

button {
  min-height: 40px;
  padding: 0 var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-1);
  background: var(--color-surface);
  color: var(--color-text);
  font: inherit;
}
</style>
