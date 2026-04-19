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
    <div class="auth-panel">
      <div class="auth-brand">
        <div class="brand-mark">TM</div>
        <h1 class="brand-title">TaskManager</h1>
        <p class="brand-sub">パスワードをリセット</p>
      </div>

      <div class="auth-card">
        <template v-if="sent">
          <div class="success-box">
            <div class="success-icon">✉</div>
            <h2>メールを送信しました</h2>
            <p>入力したメールアドレス宛にリセット用コードを送りました。メールをご確認ください。</p>
            <button class="btn-submit" @click="router.push('/login')">ログインへ戻る</button>
          </div>
        </template>

        <template v-else>
          <h2 class="card-title">パスワードリセット</h2>
          <p class="card-desc">登録済みのメールアドレスを入力してください。リセット用コードをお送りします。</p>

          <div class="field">
            <label for="email">メールアドレス</label>
            <input
              id="email"
              v-model="email"
              type="email"
              autocomplete="email"
              placeholder="you@example.com"
              @keyup.enter="onSubmit"
            />
          </div>

          <div v-if="error" class="error-box" role="alert">{{ error }}</div>

          <button class="btn-submit" :disabled="loading || !email" @click="onSubmit">
            <span v-if="loading" class="spinner"></span>
            {{ loading ? '送信中…' : 'リセットメールを送信' }}
          </button>

          <div class="auth-links">
            <RouterLink to="/login" class="link-sm">← ログインへ戻る</RouterLink>
          </div>
        </template>
      </div>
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
  background-image:
    radial-gradient(ellipse 80% 60% at 50% -10%, rgba(91,95,222,0.10) 0%, transparent 60%);
  padding: 2rem 1rem;
}
.auth-panel {
  width: 100%;
  max-width: 380px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1.5rem;
}
.auth-brand { text-align: center; }
.brand-mark {
  width: 44px;
  height: 44px;
  background: var(--accent);
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.875rem;
  font-weight: 800;
  color: #fff;
  letter-spacing: 0.02em;
  margin-bottom: 0.625rem;
  box-shadow: 0 4px 14px rgba(91,95,222,0.35);
}
.brand-title { font-size: 1.375rem; font-weight: 700; color: var(--color-heading); letter-spacing: -0.02em; }
.brand-sub { font-size: 0.8125rem; color: var(--color-text); margin-top: 0.25rem; }

.auth-card {
  width: 100%;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-xl, 16px);
  padding: 1.75rem;
  box-shadow: var(--shadow-md);
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.card-title { font-size: 1rem; font-weight: 600; color: var(--color-heading); }
.card-desc { font-size: 0.8125rem; color: var(--color-text); line-height: 1.6; }

.field { display: flex; flex-direction: column; gap: 0.3rem; }
.field label { font-size: 0.8125rem; font-weight: 500; color: var(--color-heading); }
.field input {
  height: 38px;
  padding: 0 0.75rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md, 8px);
  background: var(--color-background);
  color: var(--color-heading);
  font-size: 0.875rem;
  transition: border-color 0.15s, box-shadow 0.15s;
}
.field input::placeholder { color: #9ca3af; }
.field input:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px rgba(91,95,222,0.12); }

.error-box {
  background: var(--danger-light, #fef2f2);
  border: 1px solid rgba(239,68,68,0.25);
  border-radius: var(--radius-md, 8px);
  padding: 0.625rem 0.75rem;
  font-size: 0.8125rem;
  color: var(--danger);
}

.btn-submit {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  height: 40px;
  background: var(--accent);
  color: #fff;
  border: none;
  border-radius: var(--radius-md, 8px);
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s, transform 0.1s;
  box-shadow: 0 2px 8px rgba(91,95,222,0.25);
}
.btn-submit:hover:not(:disabled) { background: var(--accent-hover); }
.btn-submit:active:not(:disabled) { transform: scale(0.98); }
.btn-submit:disabled { opacity: 0.55; cursor: not-allowed; box-shadow: none; }

.spinner {
  width: 14px; height: 14px;
  border: 2px solid rgba(255,255,255,0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.65s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

.auth-links { text-align: center; }
.link-sm { font-size: 0.8125rem; color: var(--accent); }
.link-sm:hover { text-decoration: underline; }

.success-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.875rem;
  text-align: center;
  padding: 0.25rem 0;
}
.success-icon {
  width: 48px;
  height: 48px;
  background: var(--accent-light, #eff0fd);
  border: 2px solid var(--accent-border, #c5c7f5);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 1.25rem;
  color: var(--accent);
}
.success-box h2 { font-size: 1rem; font-weight: 700; color: var(--color-heading); }
.success-box p { font-size: 0.8375rem; color: var(--color-text); line-height: 1.6; }
.success-box .btn-submit { width: 100%; }
</style>
