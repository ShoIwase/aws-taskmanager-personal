<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { getAccessToken } from '@/api/client'

const auth = useAuthStore()

// ── Profile ────────────────────────────────────────────────────────────────────
const displayName   = ref('')
const timezone      = ref('Asia/Tokyo')
const profileSaving = ref(false)
const profileMsg    = ref('')
const profileError  = ref('')

// ── Password ───────────────────────────────────────────────────────────────────
const currentPassword = ref('')
const newPassword     = ref('')
const confirmPassword = ref('')
const pwSaving        = ref(false)
const pwMsg           = ref('')
const pwError         = ref('')

onMounted(() => {
  displayName.value = auth.user?.displayName ?? ''
  timezone.value    = auth.user?.timezone ?? 'Asia/Tokyo'
})

async function saveProfile() {
  if (!displayName.value.trim()) { profileError.value = '表示名を入力してください'; return }
  profileSaving.value = true
  profileMsg.value    = ''
  profileError.value  = ''
  try {
    await auth.updateProfile(displayName.value.trim(), timezone.value)
    profileMsg.value = '保存しました'
  } catch (e: unknown) {
    profileError.value = e instanceof Error ? e.message : '保存に失敗しました'
  } finally {
    profileSaving.value = false
  }
}

async function changePassword() {
  if (!currentPassword.value) { pwError.value = '現在のパスワードを入力してください'; return }
  if (newPassword.value.length < 8) { pwError.value = '新しいパスワードは8文字以上で入力してください'; return }
  if (newPassword.value !== confirmPassword.value) { pwError.value = 'パスワードが一致しません'; return }
  pwSaving.value = true
  pwMsg.value    = ''
  pwError.value  = ''
  try {
    await auth.changePassword({
      accessToken:     getAccessToken(),
      currentPassword: currentPassword.value,
      newPassword:     newPassword.value,
    })
    pwMsg.value      = 'パスワードを変更しました'
    currentPassword.value = ''
    newPassword.value     = ''
    confirmPassword.value = ''
  } catch (e: unknown) {
    pwError.value = e instanceof Error ? e.message : 'パスワード変更に失敗しました'
  } finally {
    pwSaving.value = false
  }
}
</script>

<template>
  <div>
    <h1 class="page-title">アカウント設定</h1>

    <!-- Profile -->
    <section class="section">
      <h2 class="section-title">プロフィール</h2>
      <div class="field">
        <label>メールアドレス</label>
        <input :value="auth.user?.email" type="email" disabled />
      </div>
      <div class="field">
        <label>表示名</label>
        <input v-model="displayName" type="text" maxlength="100" placeholder="表示名" />
      </div>
      <div class="field">
        <label>タイムゾーン</label>
        <select v-model="timezone">
          <option value="Asia/Tokyo">Asia/Tokyo (JST)</option>
          <option value="UTC">UTC</option>
          <option value="America/New_York">America/New_York (EST)</option>
          <option value="America/Los_Angeles">America/Los_Angeles (PST)</option>
          <option value="Europe/London">Europe/London (GMT)</option>
          <option value="Europe/Paris">Europe/Paris (CET)</option>
        </select>
      </div>
      <p v-if="profileError" class="error-msg">{{ profileError }}</p>
      <p v-if="profileMsg" class="success-msg">{{ profileMsg }}</p>
      <button class="btn-primary" :disabled="profileSaving" @click="saveProfile">
        {{ profileSaving ? '保存中…' : '保存' }}
      </button>
    </section>

    <!-- Password -->
    <section class="section">
      <h2 class="section-title">パスワード変更</h2>
      <div class="field">
        <label>現在のパスワード</label>
        <input v-model="currentPassword" type="password" autocomplete="current-password" />
      </div>
      <div class="field">
        <label>新しいパスワード</label>
        <input v-model="newPassword" type="password" autocomplete="new-password" placeholder="8文字以上" />
      </div>
      <div class="field">
        <label>新しいパスワード（確認）</label>
        <input v-model="confirmPassword" type="password" autocomplete="new-password" />
      </div>
      <p v-if="pwError" class="error-msg">{{ pwError }}</p>
      <p v-if="pwMsg" class="success-msg">{{ pwMsg }}</p>
      <button class="btn-primary" :disabled="pwSaving" @click="changePassword">
        {{ pwSaving ? '変更中…' : 'パスワードを変更' }}
      </button>
    </section>
  </div>
</template>

<style scoped>
.page-title { font-size: 1.25rem; font-weight: 700; margin: 0 0 1.25rem; color: var(--color-heading); }

.section {
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  padding: 1.25rem;
  margin-bottom: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.section-title { font-size: 0.95rem; font-weight: 700; margin: 0; color: var(--color-heading); }

.field { display: flex; flex-direction: column; gap: 0.25rem; }
.field label { font-size: 0.8rem; font-weight: 500; }
.field input, .field select {
  padding: 0.4rem 0.6rem;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-background);
  color: var(--color-text);
  font-size: 0.875rem;
  font-family: inherit;
  transition: border-color 0.15s, box-shadow 0.15s;
}
.field input:disabled { opacity: 0.6; cursor: not-allowed; }
.field input:focus, .field select:focus {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 3px rgba(91,95,222,0.12);
}

.error-msg { color: var(--danger); font-size: 0.8rem; margin: 0; }
.success-msg { color: var(--success); font-size: 0.8rem; margin: 0; }

.btn-primary {
  padding: 0.45rem 0.9rem;
  background: var(--accent);
  color: #fff;
  border: none;
  border-radius: var(--radius-md);
  font-size: 0.85rem;
  font-weight: 600;
  cursor: pointer;
  align-self: flex-start;
  transition: opacity 0.15s;
}
.btn-primary:hover:not(:disabled) { opacity: 0.88; }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
</style>
