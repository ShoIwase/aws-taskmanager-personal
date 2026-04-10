<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router    = useRouter()
const authStore = useAuthStore()

const displayName = ref('')
const email       = ref('')
const password    = ref('')
const confirm     = ref('')
const done        = ref(false)

const passwordMismatch = () => password.value && confirm.value && password.value !== confirm.value

async function onSubmit() {
  if (passwordMismatch()) return
  try {
    await authStore.signup(email.value, password.value, displayName.value)
    done.value = true
  } catch {
    // error shown via authStore.error
  }
}
</script>

<template>
  <div class="auth-page">
    <div class="auth-card">
      <h1 class="auth-title">TaskManager</h1>
      <h2 class="auth-subtitle">新規登録</h2>

      <template v-if="done">
        <p class="success-msg">
          登録完了！確認メールをご確認ください。確認後、<RouterLink to="/login">ログイン</RouterLink>できます。
        </p>
      </template>

      <template v-else>
        <form @submit.prevent="onSubmit" class="auth-form" novalidate>
          <div class="field">
            <label for="displayName">表示名</label>
            <input
              id="displayName"
              v-model="displayName"
              type="text"
              autocomplete="name"
              required
              placeholder="田中 太郎"
              maxlength="100"
            />
          </div>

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
            <label for="password">パスワード（8文字以上）</label>
            <input
              id="password"
              v-model="password"
              type="password"
              autocomplete="new-password"
              required
              minlength="8"
              placeholder="••••••••"
            />
          </div>

          <div class="field">
            <label for="confirm">パスワード確認</label>
            <input
              id="confirm"
              v-model="confirm"
              type="password"
              autocomplete="new-password"
              required
              placeholder="••••••••"
            />
            <span v-if="passwordMismatch()" class="error-msg">パスワードが一致しません</span>
          </div>

          <p v-if="authStore.error" class="error-msg" role="alert">
            {{ authStore.error }}
          </p>

          <button
            type="submit"
            class="btn-primary"
            :disabled="authStore.loading || !email || !password || !confirm || !!passwordMismatch()"
          >
            {{ authStore.loading ? '登録中…' : '登録する' }}
          </button>
        </form>

        <p class="auth-link">
          アカウントをお持ちですか？
          <RouterLink to="/login">ログイン</RouterLink>
        </p>
      </template>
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
.auth-title { font-size: 1.5rem; font-weight: 700; text-align: center; margin-bottom: 0.25rem; color: var(--color-heading); }
.auth-subtitle { font-size: 1rem; font-weight: 400; text-align: center; margin-bottom: 1.5rem; color: var(--color-text); }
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
.success-msg { color: #4caf50; font-size: 0.9rem; line-height: 1.6; }
.success-msg a { color: #4f81ff; }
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
