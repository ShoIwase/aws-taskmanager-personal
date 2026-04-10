<script setup lang="ts">
import { ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router    = useRouter()
const route     = useRoute()
const authStore = useAuthStore()

const email    = ref('')
const password = ref('')

async function onSubmit() {
  try {
    await authStore.login(email.value, password.value)
    const redirect = (route.query.redirect as string) || '/'
    router.push(redirect)
  } catch {
    // error is shown via authStore.error
  }
}
</script>

<template>
  <div class="auth-page">
    <div class="auth-card">
      <h1 class="auth-title">TaskManager</h1>
      <h2 class="auth-subtitle">ログイン</h2>

      <form @submit.prevent="onSubmit" class="auth-form" novalidate>
        <div class="field">
          <label for="email">メールアドレス</label>
          <input
            id="email"
            v-model="email"
            type="email"
            autocomplete="email"
            required
            placeholder="you@example.com"
          />
        </div>

        <div class="field">
          <label for="password">パスワード</label>
          <input
            id="password"
            v-model="password"
            type="password"
            autocomplete="current-password"
            required
            placeholder="••••••••"
          />
        </div>

        <p v-if="authStore.error" class="error-msg" role="alert">
          {{ authStore.error }}
        </p>

        <button
          type="submit"
          class="btn-primary"
          :disabled="authStore.loading || !email || !password"
        >
          {{ authStore.loading ? 'ログイン中…' : 'ログイン' }}
        </button>
      </form>

      <p class="auth-link">
        <RouterLink to="/forgot-password">パスワードを忘れた方</RouterLink>
      </p>
      <p class="auth-link">
        アカウントをお持ちでないですか？
        <RouterLink to="/signup">新規登録</RouterLink>
      </p>
    </div>
  </div>
</template>

<style scoped>
.auth-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--color-background);
}

.auth-card {
  width: 100%;
  max-width: 400px;
  padding: 2rem;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  background: var(--color-background-soft);
}

.auth-title {
  font-size: 1.5rem;
  font-weight: 700;
  text-align: center;
  margin-bottom: 0.25rem;
  color: var(--color-heading);
}

.auth-subtitle {
  font-size: 1rem;
  font-weight: 400;
  text-align: center;
  margin-bottom: 1.5rem;
  color: var(--color-text);
}

.auth-form { display: flex; flex-direction: column; gap: 1rem; }

.field { display: flex; flex-direction: column; gap: 0.25rem; }
.field label { font-size: 0.875rem; font-weight: 500; color: var(--color-heading); }
.field input {
  padding: 0.5rem 0.75rem;
  border: 1px solid var(--color-border);
  border-radius: 4px;
  background: var(--color-background);
  color: var(--color-text);
  font-size: 0.9rem;
}
.field input:focus { outline: 2px solid #4f81ff; outline-offset: 1px; }

.error-msg { color: #e05252; font-size: 0.875rem; margin: 0; }

.btn-primary {
  padding: 0.6rem 1rem;
  background: #4f81ff;
  color: #fff;
  border: none;
  border-radius: 4px;
  font-size: 0.9rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s;
}
.btn-primary:hover:not(:disabled) { background: #3a68e0; }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }

.auth-link { margin-top: 1rem; text-align: center; font-size: 0.875rem; }
.auth-link a { color: #4f81ff; }
</style>
