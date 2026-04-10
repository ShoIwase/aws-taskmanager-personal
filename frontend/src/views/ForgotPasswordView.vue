<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { auth as authApi } from '@/api/client'

const router   = useRouter()
const email    = ref('')
const loading  = ref(false)
const error    = ref('')
const sent     = ref(false)

async function onSubmit() {
  if (!email.value.trim()) { error.value = 'メールアドレスを入力してください'; return }
  loading.value = true
  error.value   = ''
  try {
    await authApi.forgotPassword(email.value.trim())
    sent.value = true
  } catch (e: unknown) {
    error.value = e instanceof Error ? e.message : '送信に失敗しました'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="auth-page">
    <div class="auth-card">
      <h1 class="auth-title">パスワードリセット</h1>

      <div v-if="sent" class="success-msg">
        <p>パスワードリセットメールを送信しました。</p>
        <p>メールに記載のコードを確認してください。</p>
        <button class="btn-primary mt" @click="router.push('/login')">ログインへ戻る</button>
      </div>

      <template v-else>
        <p class="auth-sub">登録済みのメールアドレスを入力してください。</p>

        <div class="field">
          <label>メールアドレス</label>
          <input v-model="email" type="email" autocomplete="email" placeholder="you@example.com" @keyup.enter="onSubmit" />
        </div>

        <p v-if="error" class="error-msg">{{ error }}</p>

        <button class="btn-primary" :disabled="loading" @click="onSubmit">
          {{ loading ? '送信中…' : '送信' }}
        </button>

        <p class="auth-link">
          <router-link to="/login">ログインへ戻る</router-link>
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
  padding: 1rem;
}
.auth-card {
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: 10px;
  padding: 2rem;
  width: 100%;
  max-width: 380px;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.auth-title { font-size: 1.25rem; font-weight: 700; margin: 0; color: var(--color-heading); }
.auth-sub { font-size: 0.875rem; color: var(--color-text); margin: 0; }
.field { display: flex; flex-direction: column; gap: 0.25rem; }
.field label { font-size: 0.8rem; font-weight: 500; }
.field input {
  padding: 0.5rem 0.75rem;
  border: 1px solid var(--color-border);
  border-radius: 4px;
  background: var(--color-background);
  color: var(--color-text);
  font-size: 0.875rem;
}
.field input:focus { outline: 2px solid #4f81ff; outline-offset: 1px; }
.btn-primary {
  padding: 0.55rem;
  background: #4f81ff;
  color: #fff;
  border: none;
  border-radius: 4px;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
}
.btn-primary:hover:not(:disabled) { background: #3a68e0; }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-primary.mt { margin-top: 0.5rem; }
.error-msg { color: #e05252; font-size: 0.8rem; margin: 0; }
.auth-link { font-size: 0.8rem; text-align: center; margin: 0; }
.auth-link a { color: #4f81ff; text-decoration: none; }
.success-msg { font-size: 0.875rem; color: var(--color-text); display: flex; flex-direction: column; gap: 0.5rem; }
</style>
