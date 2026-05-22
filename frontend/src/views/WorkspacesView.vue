<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useWorkspaceStore } from '@/stores/workspace'

const router  = useRouter()
const wsStore = useWorkspaceStore()

const showCreate  = ref(false)
const newName     = ref('')
const newDesc     = ref('')
const creating    = ref(false)
const createError = ref('')

interface InviteRow { email: string; role: 'admin' | 'member' | 'viewer' }
const inviteRows = ref<InviteRow[]>([])

function addInviteRow() {
  inviteRows.value.push({ email: '', role: 'member' })
}
function removeInviteRow(i: number) {
  inviteRows.value.splice(i, 1)
}

onMounted(() => wsStore.fetchAll())

async function onCreate() {
  if (!newName.value.trim()) return
  creating.value    = true
  createError.value = ''
  try {
    const ws = await wsStore.create({ name: newName.value.trim(), description: newDesc.value.trim() })

    // Invite members in parallel (ignore individual failures quietly)
    const toInvite = inviteRows.value.filter(r => r.email.trim())
    await Promise.allSettled(
      toInvite.map(r => wsStore.inviteMember(ws.workspaceId, { email: r.email.trim(), role: r.role }))
    )

    showCreate.value  = false
    newName.value     = ''
    newDesc.value     = ''
    inviteRows.value  = []
    router.push(`/workspaces/${ws.workspaceId}`)
  } catch (e: unknown) {
    createError.value = e instanceof Error ? e.message : '作成に失敗しました'
  } finally {
    creating.value = false
  }
}

function cancelCreate() {
  showCreate.value  = false
  newName.value     = ''
  newDesc.value     = ''
  inviteRows.value  = []
  createError.value = ''
}

async function onDelete(wsId: string) {
  if (!confirm('このワークスペースを削除しますか？')) return
  await wsStore.remove(wsId)
}

const ROLE_LABELS: Record<string, string> = {
  owner: 'オーナー', admin: '管理者', member: 'メンバー', viewer: '閲覧者',
}
const ROLE_COLORS: Record<string, string> = {
  owner: '#7c3aed', admin: '#2563eb', member: '#16a34a', viewer: '#64748b',
}
</script>

<template>
  <div class="page">
    <div class="page-header">
      <div>
        <h1 class="page-title">ワークスペース</h1>
        <p class="page-desc">チームの作業スペースを管理します</p>
      </div>
      <button class="btn-primary" @click="showCreate = true">
        <span class="btn-icon">+</span> 新規作成
      </button>
    </div>

    <!-- Create modal -->
    <Teleport to="body">
      <div v-if="showCreate" class="modal-backdrop" @click.self="cancelCreate">
        <div class="modal" role="dialog" aria-modal="true" aria-label="ワークスペース作成">
          <div class="modal-header">
            <h2 class="modal-title">新しいワークスペース</h2>
            <button class="modal-close" aria-label="閉じる" @click="cancelCreate">✕</button>
          </div>

          <div class="modal-body">
            <div class="field">
              <label for="ws-name">名前 <span class="required">*</span></label>
              <input
                id="ws-name"
                v-model="newName"
                type="text"
                placeholder="例: プロジェクトA"
                maxlength="100"
                autofocus
                @keyup.enter="!$event.isComposing && onCreate()"
              />
            </div>

            <div class="field">
              <label for="ws-desc">説明（任意）</label>
              <input
                id="ws-desc"
                v-model="newDesc"
                type="text"
                placeholder="ワークスペースの概要"
                maxlength="500"
              />
            </div>

            <!-- Members to invite -->
            <div class="invite-section">
              <div class="invite-section-header">
                <span class="invite-label">メンバーを招待（任意）</span>
                <button class="btn-add-row" type="button" @click="addInviteRow">+ 追加</button>
              </div>
              <p class="invite-hint">作成後すぐに招待できます。後からメンバー管理画面でも追加できます。</p>

              <div v-if="inviteRows.length" class="invite-rows">
                <div v-for="(row, i) in inviteRows" :key="i" class="invite-row">
                  <input
                    v-model="row.email"
                    type="email"
                    class="invite-email"
                    placeholder="user@example.com"
                  />
                  <select v-model="row.role" class="invite-role">
                    <option value="admin">管理者</option>
                    <option value="member">メンバー</option>
                    <option value="viewer">閲覧者</option>
                  </select>
                  <button class="btn-remove-row" type="button" :aria-label="`行 ${i+1} を削除`" @click="removeInviteRow(i)">✕</button>
                </div>
              </div>
            </div>

            <div v-if="createError" class="error-box" role="alert">{{ createError }}</div>
          </div>

          <div class="modal-footer">
            <button class="btn-ghost" @click="cancelCreate">キャンセル</button>
            <button class="btn-primary" :disabled="creating || !newName.trim()" @click="onCreate">
              <span v-if="creating" class="spinner"></span>
              {{ creating ? '作成中…' : '作成する' }}
            </button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Loading -->
    <div v-if="wsStore.loading && !wsStore.list.length" class="skeleton-list">
      <div v-for="i in 3" :key="i" class="skeleton-card"></div>
    </div>

    <!-- Empty state -->
    <div v-else-if="!wsStore.loading && !wsStore.list.length" class="empty-state">
      <div class="empty-icon">◫</div>
      <p class="empty-title">ワークスペースがありません</p>
      <p class="empty-desc">最初のワークスペースを作成して、タスク管理を始めましょう</p>
      <button class="btn-primary" @click="showCreate = true">ワークスペースを作成</button>
    </div>

    <!-- Workspace grid -->
    <ul v-else class="ws-grid">
      <li v-for="ws in wsStore.list" :key="ws.workspaceId" class="ws-card">
        <div class="ws-card-top">
          <div class="ws-avatar">{{ ws.name.slice(0,2).toUpperCase() }}</div>
          <span
            class="role-chip"
            :style="{ background: ROLE_COLORS[ws.role] + '18', color: ROLE_COLORS[ws.role] }"
          >{{ ROLE_LABELS[ws.role] ?? ws.role }}</span>
        </div>

        <button class="ws-name" @click="router.push(`/workspaces/${ws.workspaceId}`)">
          {{ ws.name }}
        </button>
        <p v-if="ws.description" class="ws-desc">{{ ws.description }}</p>

        <div class="ws-actions">
          <button class="action-link" @click="router.push(`/workspaces/${ws.workspaceId}`)">タスク</button>
          <button class="action-link" @click="router.push(`/workspaces/${ws.workspaceId}/members`)">メンバー</button>
          <button class="action-link" @click="router.push(`/workspaces/${ws.workspaceId}/settings`)">設定</button>
          <button
            v-if="ws.role === 'owner'"
            class="action-link danger"
            :aria-label="`ワークスペース「${ws.name}」を削除`"
            @click="onDelete(ws.workspaceId)"
          >削除</button>
        </div>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.page { max-width: 900px; }

.page-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 1.75rem;
}
.page-title { font-size: 1.375rem; font-weight: 700; color: var(--color-heading); letter-spacing: -0.02em; }
.page-desc { font-size: 0.8125rem; color: var(--color-text); margin-top: 0.125rem; }

/* Modal */
.modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.35);
  backdrop-filter: blur(3px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 200;
  padding: 1rem;
}
.modal {
  width: 100%;
  max-width: 520px;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-xl, 16px);
  box-shadow: var(--shadow-lg);
  display: flex;
  flex-direction: column;
  max-height: 90vh;
  overflow: hidden;
}
.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.25rem 1.5rem 0;
}
.modal-title { font-size: 1rem; font-weight: 700; color: var(--color-heading); }
.modal-close {
  width: 28px; height: 28px;
  display: flex; align-items: center; justify-content: center;
  background: none; border: none;
  color: var(--color-text); font-size: 0.875rem;
  border-radius: var(--radius-md); cursor: pointer;
}
.modal-close:hover { background: var(--color-background-mute); }

.modal-body {
  padding: 1.25rem 1.5rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
  overflow-y: auto;
}
.modal-footer {
  padding: 1rem 1.5rem;
  display: flex;
  justify-content: flex-end;
  gap: 0.5rem;
  border-top: 1px solid var(--color-border);
}

.field { display: flex; flex-direction: column; gap: 0.3rem; }
.field label { font-size: 0.8125rem; font-weight: 500; color: var(--color-heading); }
.required { color: var(--danger); }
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
.field input:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px rgba(91,95,222,0.12); }

/* Invite section */
.invite-section {
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md, 8px);
  padding: 0.875rem;
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
  background: var(--color-background);
}
.invite-section-header { display: flex; align-items: center; justify-content: space-between; }
.invite-label { font-size: 0.8125rem; font-weight: 600; color: var(--color-heading); }
.invite-hint { font-size: 0.75rem; color: var(--color-text); margin: 0; line-height: 1.5; }
.btn-add-row {
  font-size: 0.75rem;
  font-weight: 600;
  padding: 0.25rem 0.625rem;
  background: var(--color-background-mute);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md, 8px);
  color: var(--accent);
  cursor: pointer;
}
.btn-add-row:hover { background: var(--accent-light, #eff0fd); }

.invite-rows { display: flex; flex-direction: column; gap: 0.5rem; }
.invite-row { display: flex; align-items: center; gap: 0.5rem; }
.invite-email {
  flex: 1;
  height: 34px;
  padding: 0 0.625rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md, 8px);
  background: var(--color-background-soft);
  color: var(--color-heading);
  font-size: 0.8125rem;
}
.invite-email:focus { outline: none; border-color: var(--accent); }
.invite-role {
  height: 34px;
  padding: 0 0.5rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md, 8px);
  background: var(--color-background-soft);
  color: var(--color-heading);
  font-size: 0.8125rem;
  width: 100px;
}
.btn-remove-row {
  width: 28px; height: 28px;
  display: flex; align-items: center; justify-content: center;
  background: none; border: none;
  color: var(--color-text); font-size: 0.75rem;
  border-radius: var(--radius-md); cursor: pointer; flex-shrink: 0;
}
.btn-remove-row:hover { background: var(--danger-light, #fef2f2); color: var(--danger); }

.error-box {
  background: var(--danger-light, #fef2f2);
  border: 1px solid rgba(239,68,68,0.25);
  border-radius: var(--radius-md, 8px);
  padding: 0.625rem 0.75rem;
  font-size: 0.8125rem;
  color: var(--danger);
}

/* Skeleton */
.skeleton-list { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 1rem; }
.skeleton-card {
  height: 140px;
  background: linear-gradient(90deg, #e8eaf0 25%, #f0f2f8 50%, #e8eaf0 75%);
  background-size: 200% 100%;
  animation: shimmer 1.4s infinite;
  border-radius: var(--radius-lg, 12px);
}
@keyframes shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }

/* Empty state */
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.625rem;
  padding: 4rem 2rem;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg, 12px);
  text-align: center;
}
.empty-icon {
  font-size: 2rem;
  width: 56px; height: 56px;
  background: var(--color-background-mute);
  border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  margin-bottom: 0.5rem;
}
.empty-title { font-size: 0.9375rem; font-weight: 600; color: var(--color-heading); }
.empty-desc { font-size: 0.8125rem; color: var(--color-text); margin-bottom: 0.5rem; }

/* Workspace grid */
.ws-grid {
  list-style: none;
  padding: 0; margin: 0;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 1rem;
}
.ws-card {
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg, 12px);
  padding: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  transition: box-shadow 0.15s, border-color 0.15s;
}
.ws-card:hover {
  box-shadow: var(--shadow-md);
  border-color: var(--accent-border, #c5c7f5);
}

.ws-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 0.25rem;
}
.ws-avatar {
  width: 36px; height: 36px;
  background: var(--accent-light, #eff0fd);
  color: var(--accent);
  border-radius: var(--radius-md, 8px);
  display: flex; align-items: center; justify-content: center;
  font-size: 0.8125rem; font-weight: 700;
}
.role-chip {
  font-size: 0.7rem;
  font-weight: 600;
  padding: 0.2rem 0.5rem;
  border-radius: var(--radius-full, 9999px);
}
.ws-name {
  font-size: 0.9375rem;
  font-weight: 700;
  color: var(--color-heading);
  background: none; border: none;
  cursor: pointer; padding: 0;
  text-align: left;
  line-height: 1.3;
}
.ws-name:hover { color: var(--accent); }
.ws-desc {
  font-size: 0.8125rem;
  color: var(--color-text);
  margin: 0;
  flex: 1;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.ws-actions {
  display: flex;
  align-items: center;
  gap: 0.25rem;
  margin-top: 0.375rem;
  flex-wrap: wrap;
}
.action-link {
  font-size: 0.75rem;
  font-weight: 500;
  padding: 0.25rem 0.5rem;
  background: none;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md, 8px);
  color: var(--color-text);
  cursor: pointer;
  transition: background 0.12s, color 0.12s;
}
.action-link:hover { background: var(--color-background-mute); color: var(--color-heading); }
.action-link.danger { color: var(--danger); border-color: var(--danger); }
.action-link.danger:hover { background: var(--danger-light, #fef2f2); }

/* Buttons */
.btn-primary {
  display: inline-flex; align-items: center; gap: 0.375rem;
  height: 38px; padding: 0 1rem;
  background: var(--accent); color: #fff;
  border: none; border-radius: var(--radius-md, 8px);
  font-size: 0.875rem; font-weight: 600;
  cursor: pointer;
  box-shadow: 0 2px 8px rgba(91,95,222,0.25);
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
  font-size: 0.875rem; font-weight: 500;
  cursor: pointer;
}
.btn-ghost:hover { background: var(--color-background-mute); }

.spinner {
  width: 14px; height: 14px;
  border: 2px solid rgba(255,255,255,0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.65s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }
</style>
