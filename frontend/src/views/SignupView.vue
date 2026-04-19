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
    <div class="auth-panel">
      <div class="auth-brand">
        <div class="brand-mark">TM</div>
        <h1 class="brand-title">TaskManager</h1>
        <p class="brand-sub">アカウントを作成する</p>
      </div>

      <div class="auth-card">
        <template v-if="done">
          <div class="success-box">
            <div class="success-icon">✓</div>
            <h2>登録完了！</h2>
            <p>確認メールをご確認ください。メール内のリンクをクリックすると、ログインできます。</p>
            <RouterLink to="/login" class="btn-submit">ログインへ進む</RouterLink>
          </div>
        </template>

        <template v-else>
          <h2 class="card-title">新規登録</h2>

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
              <label for="password">パスワード <span class="label-hint">（8文字以上）</span></label>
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
                :class="{ 'input-error': passwordMismatch() }"
              />
              <span v-if="passwordMismatch()" class="field-error">パスワードが一致しません</span>
            </div>

            <div v-if="authStore.error" class="error-box" role="alert">
              {{ authStore.error }}
            </div>

            <button
              type="submit"
              class="btn-submit"
              :disabled="authStore.loading || !email || !password || !confirm || !!passwordMismatch()"
            >
              <span v-if="authStore.loading" class="spinner"></span>
              {{ authStore.loading ? '登録中…' : '登録する' }}
            </button>
          </form>

          <div class="auth-links">
            <span class="text-sm">アカウントをお持ちですか？</span>
            <RouterLink to="/login" class="link-sm">ログイン</RouterLink>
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
  max-width: 400px;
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
.brand-title {
  font-size: 1.375rem;
  font-weight: 700;
  color: var(--color-heading);
  letter-spacing: -0.02em;
}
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
  gap: 1.25rem;
}
.card-title { font-size: 1rem; font-weight: 600; color: var(--color-heading); }

.auth-form { display: flex; flex-direction: column; gap: 0.875rem; }

.field { display: flex; flex-direction: column; gap: 0.3rem; }
.field label { font-size: 0.8125rem; font-weight: 500; color: var(--color-heading); display: flex; align-items: center; gap: 0.25rem; }
.label-hint { font-size: 0.75rem; font-weight: 400; color: var(--color-text); }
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
.field input.input-error { border-color: var(--danger); }
.field-error { font-size: 0.75rem; color: var(--danger); }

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
  transition: background 0.15s, transform 0.1s, box-shadow 0.15s;
  box-shadow: 0 2px 8px rgba(91,95,222,0.25);
  text-decoration: none;
}
.btn-submit:hover:not(:disabled) { background: var(--accent-hover); box-shadow: 0 4px 12px rgba(91,95,222,0.35); }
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

.auth-links {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.375rem;
}
.text-sm { font-size: 0.8125rem; color: var(--color-text); }
.link-sm { font-size: 0.8125rem; color: var(--accent); }
.link-sm:hover { text-decoration: underline; }

/* Success state */
.success-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.875rem;
  text-align: center;
  padding: 0.5rem 0;
}
.success-icon {
  width: 48px;
  height: 48px;
  background: var(--success-light, #ecfdf5);
  border: 2px solid var(--success);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 1.25rem;
  color: var(--success);
  font-weight: 700;
}
.success-box h2 { font-size: 1rem; font-weight: 700; color: var(--color-heading); }
.success-box p { font-size: 0.8375rem; color: var(--color-text); line-height: 1.6; }
.success-box .btn-submit { width: 100%; margin-top: 0.25rem; }
</style>
