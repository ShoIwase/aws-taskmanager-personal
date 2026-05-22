<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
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

onMounted(() => store.fetchMembers(wsId))

const myRole = computed(() =>
  store.memberList.find(m => m.userId === auth.user?.userId)?.role ?? 'viewer'
)
const canManage = computed(() => ['owner', 'admin'].includes(myRole.value))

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

function cancelInvite() {
  showInvite.value  = false
  inviteEmail.value = ''
  inviteError.value = ''
}

async function changeRole(m: WorkspaceMember, role: 'admin' | 'member' | 'viewer') {
  await store.updateMemberRole(wsId, m.userId, role)
}

async function kick(m: WorkspaceMember) {
  const label = m.userId === auth.user?.userId ? '退出' : '削除'
  const name  = m.displayName || m.email
  if (!confirm(`「${name}」を${label}しますか？`)) return
  await store.removeMember(wsId, m.userId)
}

const ROLE_LABELS: Record<string, string> = {
  owner: 'オーナー', admin: '管理者', member: 'メンバー', viewer: '閲覧者',
}
const ROLE_COLORS: Record<string, string> = {
  owner: '#7c3aed', admin: '#2563eb', member: '#16a34a', viewer: '#64748b',
}

function initials(name: string, email: string) {
  if (name) return name.slice(0, 2).toUpperCase()
  return email.slice(0, 2).toUpperCase()
}
</script>

<template>
  <div class="page">
    <div class="page-header">
      <div>
        <h1 class="page-title">メンバー管理</h1>
        <p class="page-desc">{{ store.memberList.length }}人のメンバー</p>
      </div>
      <button v-if="canManage" class="btn-primary" @click="showInvite = true">
        <span class="btn-icon">+</span> メンバーを招待
      </button>
    </div>

    <!-- Invite modal -->
    <Teleport to="body">
      <div v-if="showInvite" class="modal-backdrop" @click.self="cancelInvite">
        <div class="modal" role="dialog" aria-modal="true" aria-label="メンバーを招待">
          <div class="modal-header">
            <h2 class="modal-title">メンバーを招待</h2>
            <button class="modal-close" aria-label="閉じる" @click="cancelInvite">✕</button>
          </div>

          <div class="modal-body">
            <div class="field">
              <label for="invite-email">メールアドレス <span class="required">*</span></label>
              <input
                id="invite-email"
                v-model="inviteEmail"
                type="email"
                placeholder="user@example.com"
                autofocus
                @keyup.enter="!$event.isComposing && invite()"
              />
            </div>

            <div class="field">
              <label for="invite-role">ロール</label>
              <select id="invite-role" v-model="inviteRole" class="role-select">
                <option value="admin">管理者 — タスク・メンバーを管理できる</option>
                <option value="member">メンバー — タスクを作成・編集できる</option>
                <option value="viewer">閲覧者 — タスクの閲覧のみ</option>
              </select>
            </div>

            <div v-if="inviteError" class="error-box" role="alert">{{ inviteError }}</div>
          </div>

          <div class="modal-footer">
            <button class="btn-ghost" @click="cancelInvite">キャンセル</button>
            <button class="btn-primary" :disabled="inviting || !inviteEmail.trim()" @click="invite">
              <span v-if="inviting" class="spinner"></span>
              {{ inviting ? '招待中…' : '招待する' }}
            </button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Loading skeleton -->
    <div v-if="store.loading" class="skeleton-list">
      <div v-for="i in 4" :key="i" class="skeleton-row"></div>
    </div>

    <!-- Member list -->
    <ul v-else class="member-list">
      <li v-for="m in store.memberList" :key="m.userId" class="member-card">
        <!-- Avatar -->
        <div
          class="avatar"
          :style="{ background: ROLE_COLORS[m.role] + '22', color: ROLE_COLORS[m.role] }"
        >{{ initials(m.displayName, m.email) }}</div>

        <!-- Info -->
        <div class="member-info">
          <span class="member-name">{{ m.displayName || m.email }}</span>
          <span v-if="m.displayName" class="member-email">{{ m.email }}</span>
        </div>

        <!-- Role -->
        <div class="member-right">
          <select
            v-if="m.role !== 'owner' && canManage && m.userId !== auth.user?.userId"
            :value="m.role"
            class="role-select small"
            @change="changeRole(m, ($event.target as HTMLSelectElement).value as 'admin' | 'member' | 'viewer')"
          >
            <option value="admin">管理者</option>
            <option value="member">メンバー</option>
            <option value="viewer">閲覧者</option>
          </select>
          <span
            v-else
            class="role-chip"
            :style="{ background: ROLE_COLORS[m.role] + '18', color: ROLE_COLORS[m.role] }"
          >{{ ROLE_LABELS[m.role] ?? m.role }}</span>

          <button
            v-if="m.role !== 'owner' && (m.userId === auth.user?.userId || canManage)"
            class="btn-remove"
            :aria-label="`${m.displayName || m.email}を${m.userId === auth.user?.userId ? '退出' : '削除'}`"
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
.page { max-width: 720px; }

.page-header {
  display: flex; align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 1.75rem;
}
.page-title { font-size: 1.375rem; font-weight: 700; color: var(--color-heading); letter-spacing: -0.02em; }
.page-desc { font-size: 0.8125rem; color: var(--color-text); margin-top: 0.125rem; }

/* Modal */
.modal-backdrop {
  position: fixed; inset: 0;
  background: rgba(0,0,0,0.35);
  backdrop-filter: blur(3px);
  display: flex; align-items: center; justify-content: center;
  z-index: 200; padding: 1rem;
}
.modal {
  width: 100%; max-width: 440px;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-xl, 16px);
  box-shadow: var(--shadow-lg);
}
.modal-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 1.25rem 1.5rem 0;
}
.modal-title { font-size: 1rem; font-weight: 700; color: var(--color-heading); }
.modal-close {
  width: 28px; height: 28px;
  display: flex; align-items: center; justify-content: center;
  background: none; border: none; color: var(--color-text);
  font-size: 0.875rem; border-radius: var(--radius-md); cursor: pointer;
}
.modal-close:hover { background: var(--color-background-mute); }
.modal-body { padding: 1.25rem 1.5rem; display: flex; flex-direction: column; gap: 1rem; }
.modal-footer {
  padding: 1rem 1.5rem; display: flex; justify-content: flex-end; gap: 0.5rem;
  border-top: 1px solid var(--color-border);
}

.field { display: flex; flex-direction: column; gap: 0.3rem; }
.field label { font-size: 0.8125rem; font-weight: 500; color: var(--color-heading); }
.required { color: var(--danger); }
.field input {
  height: 38px; padding: 0 0.75rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md, 8px);
  background: var(--color-background);
  color: var(--color-heading); font-size: 0.875rem;
  transition: border-color 0.15s;
}
.field input:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px rgba(91,95,222,0.12); }

.role-select {
  height: 38px; padding: 0 0.75rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md, 8px);
  background: var(--color-background);
  color: var(--color-heading); font-size: 0.875rem;
}

.error-box {
  background: var(--danger-light, #fef2f2);
  border: 1px solid rgba(239,68,68,0.25);
  border-radius: var(--radius-md, 8px);
  padding: 0.625rem 0.75rem;
  font-size: 0.8125rem; color: var(--danger);
}

/* Skeleton */
.skeleton-list { display: flex; flex-direction: column; gap: 0.5rem; }
.skeleton-row {
  height: 64px;
  background: linear-gradient(90deg, #e8eaf0 25%, #f0f2f8 50%, #e8eaf0 75%);
  background-size: 200% 100%;
  animation: shimmer 1.4s infinite;
  border-radius: var(--radius-lg, 12px);
}
@keyframes shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }

/* Member list */
.member-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 0.5rem; }
.member-card {
  display: flex; align-items: center; gap: 0.875rem;
  padding: 0.875rem 1rem;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg, 12px);
  transition: box-shadow 0.15s;
}
.member-card:hover { box-shadow: var(--shadow-sm); }

.avatar {
  width: 38px; height: 38px; flex-shrink: 0;
  border-radius: var(--radius-md, 8px);
  display: flex; align-items: center; justify-content: center;
  font-size: 0.8125rem; font-weight: 700;
}

.member-info { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 0.1rem; }
.member-name { font-size: 0.875rem; font-weight: 600; color: var(--color-heading); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.member-email { font-size: 0.75rem; color: var(--color-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.member-right { display: flex; align-items: center; gap: 0.5rem; flex-shrink: 0; }

.role-chip {
  font-size: 0.7rem; font-weight: 600;
  padding: 0.2rem 0.5rem;
  border-radius: var(--radius-full, 9999px);
  white-space: nowrap;
}

.role-select.small {
  height: 30px; padding: 0 0.5rem;
  font-size: 0.8rem;
}

.btn-remove {
  height: 30px; padding: 0 0.625rem;
  background: none;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md, 8px);
  color: var(--danger); font-size: 0.75rem; font-weight: 500;
  cursor: pointer;
  transition: background 0.12s;
}
.btn-remove:hover { background: var(--danger-light, #fef2f2); border-color: var(--danger); }

/* Buttons */
.btn-primary {
  display: inline-flex; align-items: center; gap: 0.375rem;
  height: 38px; padding: 0 1rem;
  background: var(--accent); color: #fff;
  border: none; border-radius: var(--radius-md, 8px);
  font-size: 0.875rem; font-weight: 600;
  cursor: pointer; box-shadow: 0 2px 8px rgba(91,95,222,0.25);
  transition: background 0.15s;
}
.btn-primary:hover:not(:disabled) { background: var(--accent-hover); }
.btn-primary:disabled { opacity: 0.55; cursor: not-allowed; box-shadow: none; }
.btn-icon { font-size: 1rem; line-height: 1; }

.btn-ghost {
  height: 38px; padding: 0 1rem;
  background: transparent;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md, 8px);
  color: var(--color-text);
  font-size: 0.875rem; font-weight: 500; cursor: pointer;
}
.btn-ghost:hover { background: var(--color-background-mute); }

.spinner {
  width: 14px; height: 14px;
  border: 2px solid rgba(255,255,255,0.3);
  border-top-color: #fff; border-radius: 50%;
  animation: spin 0.65s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }
</style>
