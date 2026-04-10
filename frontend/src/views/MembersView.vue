<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useWorkspaceStore } from '@/stores/workspace'
import { useAuthStore } from '@/stores/auth'
import type { WorkspaceMember } from '@/api/types'

const route   = useRoute()
const wsId    = route.params.wsId as string
const store   = useWorkspaceStore()
const auth    = useAuthStore()

const inviteEmail = ref('')
const inviteRole  = ref<'admin' | 'member' | 'viewer'>('member')
const inviteError = ref('')
const inviting    = ref(false)
const showInvite  = ref(false)

onMounted(async () => {
  await store.fetchMembers(wsId)
})

async function invite() {
  if (!inviteEmail.value.trim()) { inviteError.value = 'メールアドレスを入力してください'; return }
  inviting.value    = true
  inviteError.value = ''
  try {
    await store.inviteMember(wsId, { email: inviteEmail.value.trim(), role: inviteRole.value })
    inviteEmail.value = ''
    showInvite.value  = false
  } catch (e: unknown) {
    inviteError.value = e instanceof Error ? e.message : '招待に失敗しました'
  } finally {
    inviting.value = false
  }
}

async function changeRole(m: WorkspaceMember, role: 'admin' | 'member' | 'viewer') {
  await store.updateMemberRole(wsId, m.userId, role)
}

async function kick(m: WorkspaceMember) {
  if (!confirm(`「${m.displayName}」をワークスペースから削除しますか？`)) return
  await store.removeMember(wsId, m.userId)
}

const myRole = () => store.memberList.find(m => m.userId === auth.user?.userId)?.role ?? 'viewer'

const ROLE_LABELS: Record<string, string> = {
  owner: 'オーナー', admin: '管理者', member: 'メンバー', viewer: '閲覧者',
}
</script>

<template>
  <div>
    <div class="header-row">
      <h1 class="page-title">メンバー管理</h1>
      <button
        v-if="['owner', 'admin'].includes(myRole())"
        class="btn-primary"
        @click="showInvite = !showInvite"
      >
        + メンバーを招待
      </button>
    </div>

    <!-- Invite form -->
    <div v-if="showInvite" class="invite-form">
      <div class="field-row">
        <div class="field">
          <label>メールアドレス</label>
          <input v-model="inviteEmail" type="email" placeholder="user@example.com" />
        </div>
        <div class="field narrow">
          <label>ロール</label>
          <select v-model="inviteRole">
            <option value="admin">管理者</option>
            <option value="member">メンバー</option>
            <option value="viewer">閲覧者</option>
          </select>
        </div>
      </div>
      <p v-if="inviteError" class="error-msg">{{ inviteError }}</p>
      <div class="form-actions">
        <button class="btn-ghost" @click="showInvite = false">キャンセル</button>
        <button class="btn-primary" :disabled="inviting" @click="invite">
          {{ inviting ? '送信中…' : '招待' }}
        </button>
      </div>
    </div>

    <!-- Member list -->
    <p v-if="store.loading" class="hint">読み込み中…</p>
    <ul v-else class="member-list">
      <li v-for="m in store.memberList" :key="m.userId" class="member-item">
        <div class="member-info">
          <span class="member-name">{{ m.displayName || m.email }}</span>
          <span class="member-email">{{ m.email }}</span>
        </div>
        <div class="member-actions">
          <select
            v-if="m.role !== 'owner' && ['owner', 'admin'].includes(myRole()) && m.userId !== auth.user?.userId"
            :value="m.role"
            class="role-select"
            @change="changeRole(m, ($event.target as HTMLSelectElement).value as 'admin' | 'member' | 'viewer')"
          >
            <option value="admin">管理者</option>
            <option value="member">メンバー</option>
            <option value="viewer">閲覧者</option>
          </select>
          <span v-else class="role-badge">{{ ROLE_LABELS[m.role] ?? m.role }}</span>

          <button
            v-if="m.role !== 'owner' && (m.userId === auth.user?.userId || ['owner', 'admin'].includes(myRole()))"
            class="btn-danger small"
            @click="kick(m)"
          >
            {{ m.userId === auth.user?.userId ? '退出' : '削除' }}
          </button>
        </div>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.header-row { display: flex; align-items: center; gap: 1rem; margin-bottom: 1.25rem; }
.page-title { font-size: 1.25rem; font-weight: 700; margin: 0; color: var(--color-heading); flex: 1; }

.invite-form {
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: 8px;
  padding: 1rem;
  margin-bottom: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.field-row { display: grid; grid-template-columns: 1fr auto; gap: 0.75rem; }
.field { display: flex; flex-direction: column; gap: 0.25rem; }
.field.narrow { width: 120px; }
.field label { font-size: 0.8rem; font-weight: 500; }
.field input, .field select {
  padding: 0.4rem 0.6rem;
  border: 1px solid var(--color-border);
  border-radius: 4px;
  background: var(--color-background);
  color: var(--color-text);
  font-size: 0.875rem;
}
.form-actions { display: flex; justify-content: flex-end; gap: 0.5rem; }
.error-msg { color: #e05252; font-size: 0.8rem; margin: 0; }

.member-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 0.5rem; }
.member-item {
  display: flex;
  align-items: center;
  gap: 1rem;
  padding: 0.75rem 1rem;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: 6px;
}
.member-info { flex: 1; display: flex; flex-direction: column; gap: 0.15rem; }
.member-name  { font-size: 0.9rem; font-weight: 600; color: var(--color-heading); }
.member-email { font-size: 0.75rem; color: var(--color-text); }
.member-actions { display: flex; align-items: center; gap: 0.5rem; }
.role-badge {
  font-size: 0.75rem;
  padding: 0.15rem 0.5rem;
  border-radius: 3px;
  background: var(--color-background-mute);
  border: 1px solid var(--color-border);
  color: var(--color-text);
}
.role-select {
  padding: 0.3rem 0.5rem;
  border: 1px solid var(--color-border);
  border-radius: 4px;
  background: var(--color-background);
  color: var(--color-text);
  font-size: 0.8rem;
}
.hint { color: var(--color-text); font-size: 0.875rem; }

.btn-primary {
  padding: 0.45rem 0.9rem;
  background: #4f81ff;
  color: #fff;
  border: none;
  border-radius: 4px;
  font-size: 0.85rem;
  font-weight: 600;
  cursor: pointer;
}
.btn-primary:hover:not(:disabled) { background: #3a68e0; }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }

.btn-ghost {
  padding: 0.45rem 0.9rem;
  background: transparent;
  color: var(--color-text);
  border: 1px solid var(--color-border);
  border-radius: 4px;
  font-size: 0.85rem;
  cursor: pointer;
}
.btn-ghost:hover { background: var(--color-background-mute); }

.btn-danger {
  padding: 0.3rem 0.6rem;
  background: transparent;
  color: #e05252;
  border: 1px solid #e05252;
  border-radius: 4px;
  font-size: 0.8rem;
  cursor: pointer;
}
.btn-danger:hover { background: #fdecea; }
.small { font-size: 0.8rem; padding: 0.3rem 0.6rem; }
</style>
