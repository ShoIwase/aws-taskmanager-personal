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

onMounted(() => wsStore.fetchAll())

async function onCreate() {
  if (!newName.value.trim()) return
  creating.value    = true
  createError.value = ''
  try {
    const ws = await wsStore.create({ name: newName.value.trim(), description: newDesc.value.trim() })
    showCreate.value = false
    newName.value    = ''
    newDesc.value    = ''
    router.push(`/workspaces/${ws.workspaceId}`)
  } catch (e: unknown) {
    createError.value = e instanceof Error ? e.message : '作成に失敗しました'
  } finally {
    creating.value = false
  }
}

async function onDelete(wsId: string) {
  if (!confirm('このワークスペースを削除しますか？')) return
  await wsStore.remove(wsId)
}
</script>

<template>
  <div>
    <div class="title-row">
      <h1 class="page-title">ワークスペース</h1>
      <button class="btn-primary" @click="showCreate = !showCreate">+ 新規作成</button>
    </div>

    <!-- Create form -->
    <div
      v-if="showCreate"
      class="create-form"
      role="region"
      aria-label="ワークスペース作成フォーム"
    >
      <div class="field">
        <label for="ws-name">名前 <span class="required">*</span></label>
        <input
          id="ws-name"
          v-model="newName"
          type="text"
          placeholder="例: プロジェクトA"
          maxlength="100"
          required
          :aria-required="true"
          @keyup.enter="onCreate"
        />
      </div>
      <div class="field">
        <label for="ws-desc">説明（任意）</label>
        <input
          id="ws-desc"
          v-model="newDesc"
          type="text"
          placeholder="概要を入力"
          maxlength="500"
          @keyup.enter="onCreate"
        />
      </div>
      <p v-if="createError" class="error-msg" role="alert" aria-live="assertive">{{ createError }}</p>
      <div class="form-actions">
        <button class="btn-ghost" @click="showCreate = false">キャンセル</button>
        <button
          class="btn-primary"
          :disabled="creating || !newName.trim()"
          :aria-busy="creating"
          @click="onCreate"
        >
          {{ creating ? '作成中…' : '作成' }}
        </button>
      </div>
    </div>

    <!-- Loading -->
    <p v-if="wsStore.loading && !wsStore.list.length" class="hint">読み込み中…</p>

    <!-- Empty state -->
    <div v-else-if="!wsStore.loading && !wsStore.list.length" class="empty">
      <p>まだワークスペースがありません。</p>
      <button class="btn-primary" @click="showCreate = true">最初のワークスペースを作成</button>
    </div>

    <!-- Workspace list -->
    <ul v-else class="ws-list">
      <li v-for="ws in wsStore.list" :key="ws.workspaceId" class="ws-card">
        <div class="ws-main">
          <button class="ws-name" @click="router.push(`/workspaces/${ws.workspaceId}`)">
            {{ ws.name }}
          </button>
          <span class="role-badge">{{ ws.role }}</span>
        </div>
        <p v-if="ws.description" class="ws-desc">{{ ws.description }}</p>
        <div class="ws-actions">
          <button class="btn-ghost small" @click="router.push(`/workspaces/${ws.workspaceId}`)">タスク →</button>
          <button class="btn-ghost small" @click="router.push(`/workspaces/${ws.workspaceId}/members`)">メンバー</button>
          <button class="btn-ghost small" @click="router.push(`/workspaces/${ws.workspaceId}/settings`)">設定</button>
          <button
            v-if="ws.role === 'owner'"
            class="btn-danger small"
            :aria-label="`ワークスペース「${ws.name}」を削除`"
            @click="onDelete(ws.workspaceId)"
          >削除</button>
        </div>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.title-row { display: flex; align-items: center; justify-content: space-between; margin-bottom: 1.25rem; }
.page-title { font-size: 1.25rem; font-weight: 700; margin: 0; color: var(--color-heading); }

.create-form {
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: 8px;
  padding: 1rem;
  margin-bottom: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.field { display: flex; flex-direction: column; gap: 0.25rem; }
.field label { font-size: 0.8rem; font-weight: 500; color: var(--color-heading); }
.field input {
  padding: 0.4rem 0.6rem;
  border: 1px solid var(--color-border);
  border-radius: 4px;
  background: var(--color-background);
  color: var(--color-text);
  font-size: 0.875rem;
}
.field input:focus { outline: 2px solid #4f81ff; outline-offset: 1px; }
.form-actions { display: flex; justify-content: flex-end; gap: 0.5rem; }
.error-msg { color: #e05252; font-size: 0.8rem; margin: 0; }
.required { color: #e05252; }

.ws-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 0.75rem; }
.ws-card {
  border: 1px solid var(--color-border);
  border-radius: 8px;
  padding: 1rem;
  background: var(--color-background-soft);
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}
.ws-main { display: flex; align-items: center; gap: 0.5rem; }
.ws-name {
  font-size: 1rem;
  font-weight: 600;
  color: #4f81ff;
  background: none;
  border: none;
  cursor: pointer;
  padding: 0;
  flex: 1;
  text-align: left;
}
.ws-name:hover { text-decoration: underline; }
.role-badge {
  font-size: 0.7rem;
  padding: 0.1rem 0.4rem;
  border-radius: 3px;
  background: var(--color-background-mute);
  border: 1px solid var(--color-border);
  color: var(--color-text);
}
.ws-desc { font-size: 0.85rem; color: var(--color-text); margin: 0; }
.ws-actions { display: flex; gap: 0.4rem; flex-wrap: wrap; margin-top: 0.25rem; }

.hint { color: var(--color-text); font-size: 0.875rem; }
.empty { text-align: center; padding: 3rem 0; color: var(--color-text); }
.empty button { margin-top: 1rem; }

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
  padding: 0.45rem 0.9rem;
  background: transparent;
  color: #e05252;
  border: 1px solid #e05252;
  border-radius: 4px;
  font-size: 0.85rem;
  cursor: pointer;
}
.btn-danger:hover { background: #fdecea; }
.small { font-size: 0.8rem; padding: 0.3rem 0.6rem; }
</style>
