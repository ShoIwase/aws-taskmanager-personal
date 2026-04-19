<script setup lang="ts">
import { ref, onMounted, computed, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useTaskStore } from '@/stores/task'
import { useWorkspaceStore } from '@/stores/workspace'
import { useAuthStore } from '@/stores/auth'
import { useWebSocket } from '@/composables/useWebSocket'
import type { Task, TaskStatus, TaskPriority } from '@/api/types'

const route   = useRoute()
const router  = useRouter()
const wsId    = route.params.wsId as string

const taskStore = useTaskStore()
const wsStore   = useWorkspaceStore()
const authStore = useAuthStore()
const { connect, disconnect, connected } = useWebSocket(wsId)

// ── Filters ────────────────────────────────────────────────────────────────────
const statusFilter   = ref<TaskStatus | ''>('')
const priorityFilter = ref<TaskPriority | ''>('')
const categoryFilter = ref('')
const keyword        = ref('')
const myTasksOnly    = ref(false)
const sortOrder      = ref<'created_desc' | 'created_asc' | 'due_asc' | 'due_desc'>('created_desc')

// ── Form state ─────────────────────────────────────────────────────────────────
const showForm    = ref(false)
const editingTask = ref<Task | null>(null)

const form = ref({
  title:       '',
  description: '',
  status:      'todo' as TaskStatus,
  priority:    'medium' as TaskPriority,
  dueDate:     '',
  categoryId:  '',
  tagIds:      [] as string[],
  assigneeIds: [] as string[],
})
const formError   = ref('')
const submitting  = ref(false)
const modalRef    = ref<HTMLElement | null>(null)
const titleInputRef = ref<HTMLInputElement | null>(null)

// ── Lifecycle ──────────────────────────────────────────────────────────────────
onMounted(async () => {
  await wsStore.select(wsId)
  await Promise.all([
    taskStore.fetchAll(wsId),
    wsStore.fetchCategories(wsId),
    wsStore.fetchTags(wsId),
    wsStore.fetchMembers(wsId),
  ])
  connect()
})

// ── Computed ───────────────────────────────────────────────────────────────────
const filteredTasks = computed(() => {
  let tasks = taskStore.list.filter(t => !t.parentId) // top-level only
  if (statusFilter.value)   tasks = tasks.filter(t => t.status === statusFilter.value)
  if (priorityFilter.value) tasks = tasks.filter(t => t.priority === priorityFilter.value)
  if (categoryFilter.value) tasks = tasks.filter(t => t.categoryId === categoryFilter.value)
  if (myTasksOnly.value && authStore.user) {
    const uid = authStore.user.userId
    tasks = tasks.filter(t => (t.assignees ?? []).some(a => a.userId === uid))
  }
  if (keyword.value.trim()) {
    const kw = keyword.value.trim().toLowerCase()
    tasks = tasks.filter(t =>
      t.title.toLowerCase().includes(kw) ||
      t.description?.toLowerCase().includes(kw),
    )
  }
  return [...tasks].sort((a, b) => {
    switch (sortOrder.value) {
      case 'created_asc':  return a.createdAt - b.createdAt
      case 'due_asc':      return (a.dueDate ?? Infinity) - (b.dueDate ?? Infinity)
      case 'due_desc':     return (b.dueDate ?? 0) - (a.dueDate ?? 0)
      case 'created_desc':
      default:             return b.createdAt - a.createdAt
    }
  })
})

const workspaceName = computed(() => wsStore.current?.name ?? 'ワークスペース')

// ── Form helpers ───────────────────────────────────────────────────────────────
function openCreate() {
  editingTask.value = null
  form.value = { title: '', description: '', status: 'todo', priority: 'medium', dueDate: '', categoryId: '', tagIds: [], assigneeIds: [] }
  formError.value = ''
  showForm.value  = true
  nextTick(() => titleInputRef.value?.focus())
}

function openEdit(task: Task) {
  editingTask.value = task
  form.value = {
    title:       task.title,
    description: task.description ?? '',
    status:      task.status,
    priority:    task.priority,
    dueDate:     task.dueDate ? new Date(task.dueDate * 1000).toISOString().slice(0, 10) : '',
    categoryId:  task.categoryId ?? '',
    tagIds:      (task.tags ?? []).map(t => t.tagId),
    assigneeIds: (task.assignees ?? []).map(a => a.userId),
  }
  formError.value = ''
  showForm.value  = true
  nextTick(() => titleInputRef.value?.focus())
}

function cancelForm() { showForm.value = false; editingTask.value = null }

function onModalKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape') cancelForm()
}

function toggleTag(tagId: string) {
  form.value.tagIds = form.value.tagIds.includes(tagId)
    ? form.value.tagIds.filter(id => id !== tagId)
    : [...form.value.tagIds, tagId]
}

function toggleAssignee(userId: string) {
  form.value.assigneeIds = form.value.assigneeIds.includes(userId)
    ? form.value.assigneeIds.filter(id => id !== userId)
    : [...form.value.assigneeIds, userId]
}

async function onSubmit() {
  if (!form.value.title.trim()) { formError.value = 'タイトルは必須です'; return }
  submitting.value = true
  formError.value  = ''
  const dueDate = form.value.dueDate
    ? Math.floor(new Date(form.value.dueDate).getTime() / 1000)
    : undefined
  const payload = {
    title:       form.value.title.trim(),
    description: form.value.description.trim() || undefined,
    status:      form.value.status,
    priority:    form.value.priority,
    dueDate,
    categoryId:  form.value.categoryId || undefined,
    tagIds:      form.value.tagIds,
    assigneeIds: form.value.assigneeIds,
  }
  try {
    if (editingTask.value) {
      await taskStore.update(wsId, editingTask.value.taskId, payload)
    } else {
      await taskStore.create(wsId, payload)
    }
    cancelForm()
  } catch (e: unknown) {
    formError.value = e instanceof Error ? e.message : '保存に失敗しました'
  } finally {
    submitting.value = false
  }
}

async function onStatusChange(task: Task, status: TaskStatus) {
  await taskStore.update(wsId, task.taskId, { status })
}

async function onDelete(task: Task) {
  if (!confirm(`「${task.title}」を削除しますか？`)) return
  await taskStore.remove(wsId, task.taskId)
}

// ── UI helpers ─────────────────────────────────────────────────────────────────
const STATUS_LABELS: Record<TaskStatus, string> = {
  todo: '未着手', in_progress: '進行中', in_review: 'レビュー中', done: '完了', cancelled: 'キャンセル',
}
const PRIORITY_COLORS: Record<TaskPriority, string> = {
  none: '#9e9e9e', low: '#8bc34a', medium: '#ffa726', high: '#ef5350', urgent: '#b71c1c',
}
function formatDate(ts: number | null | undefined) {
  if (!ts) return ''
  return new Date(ts * 1000).toLocaleDateString('ja-JP')
}

function categoryName(catId: string | undefined) {
  if (!catId) return null
  return wsStore.catList.find(c => c.categoryId === catId)?.name ?? null
}
</script>

<template>
  <div>
    <!-- Header -->
    <div class="header-row">
      <h1 class="page-title">{{ workspaceName }}</h1>
      <span class="ws-status" :class="{ connected }">
        {{ connected ? '● リアルタイム' : '○ オフライン' }}
      </span>
      <button class="btn-primary" @click="openCreate">+ タスク追加</button>
    </div>

    <!-- Filters -->
    <div class="filters">
      <input v-model="keyword" type="text" placeholder="キーワード検索…" class="filter-input" />
      <select v-model="statusFilter" class="filter-select">
        <option value="">すべてのステータス</option>
        <option value="todo">未着手</option>
        <option value="in_progress">進行中</option>
        <option value="in_review">レビュー中</option>
        <option value="done">完了</option>
        <option value="cancelled">キャンセル</option>
      </select>
      <select v-model="priorityFilter" class="filter-select">
        <option value="">すべての優先度</option>
        <option value="none">-</option>
        <option value="low">低</option>
        <option value="medium">中</option>
        <option value="high">高</option>
        <option value="urgent">緊急</option>
      </select>
      <select v-model="categoryFilter" class="filter-select">
        <option value="">すべてのカテゴリ</option>
        <option v-for="c in wsStore.catList" :key="c.categoryId" :value="c.categoryId">
          {{ c.name }}
        </option>
      </select>
      <select v-model="sortOrder" class="filter-select">
        <option value="created_desc">作成日 新しい順</option>
        <option value="created_asc">作成日 古い順</option>
        <option value="due_asc">期限 近い順</option>
        <option value="due_desc">期限 遠い順</option>
      </select>
      <label class="my-tasks-check">
        <input v-model="myTasksOnly" type="checkbox" />
        自分のタスク
      </label>
    </div>

    <!-- Task form modal -->
    <div
      v-if="showForm"
      class="modal-backdrop"
      @click.self="cancelForm"
      @keydown="onModalKeydown"
    >
      <div
        ref="modalRef"
        class="modal"
        role="dialog"
        :aria-modal="true"
        :aria-labelledby="editingTask ? 'modal-title-edit' : 'modal-title-new'"
      >
        <h2 class="modal-title" :id="editingTask ? 'modal-title-edit' : 'modal-title-new'">
          {{ editingTask ? 'タスクを編集' : '新しいタスク' }}
        </h2>

        <div class="field">
          <label for="task-title">タイトル <span aria-hidden="true">*</span><span class="sr-only">（必須）</span></label>
          <input
            id="task-title"
            ref="titleInputRef"
            v-model="form.title"
            type="text"
            maxlength="200"
            placeholder="タスク名を入力"
            autocomplete="off"
            required
            :aria-required="true"
          />
        </div>

        <div class="field">
          <label>説明</label>
          <textarea v-model="form.description" rows="3" maxlength="10000" placeholder="詳細を入力（任意）" />
        </div>

        <div class="field-row">
          <div class="field">
            <label>ステータス</label>
            <select v-model="form.status">
              <option value="todo">未着手</option>
              <option value="in_progress">進行中</option>
              <option value="in_review">レビュー中</option>
              <option value="done">完了</option>
              <option value="cancelled">キャンセル</option>
            </select>
          </div>
          <div class="field">
            <label>優先度</label>
            <select v-model="form.priority">
              <option value="none">-</option>
              <option value="low">低</option>
              <option value="medium">中</option>
              <option value="high">高</option>
              <option value="urgent">緊急</option>
            </select>
          </div>
          <div class="field">
            <label>期限</label>
            <input v-model="form.dueDate" type="date" />
          </div>
        </div>

        <div v-if="wsStore.catList.length" class="field">
          <label>カテゴリ</label>
          <select v-model="form.categoryId">
            <option value="">なし</option>
            <option v-for="c in wsStore.catList" :key="c.categoryId" :value="c.categoryId">
              {{ c.name }}
            </option>
          </select>
        </div>

        <div v-if="wsStore.tagList.length" class="field">
          <label>タグ</label>
          <div class="chip-selector">
            <button
              v-for="tag in wsStore.tagList"
              :key="tag.tagId"
              type="button"
              class="chip-btn"
              :class="{ selected: form.tagIds.includes(tag.tagId) }"
              :style="form.tagIds.includes(tag.tagId) ? { background: tag.color, borderColor: tag.color } : {}"
              @click="toggleTag(tag.tagId)"
            >{{ tag.name }}</button>
          </div>
        </div>

        <div v-if="wsStore.memberList.length" class="field">
          <label>担当者</label>
          <div class="chip-selector">
            <button
              v-for="m in wsStore.memberList"
              :key="m.userId"
              type="button"
              class="chip-btn"
              :class="{ selected: form.assigneeIds.includes(m.userId) }"
              @click="toggleAssignee(m.userId)"
            >{{ m.displayName || m.email }}</button>
          </div>
        </div>

        <p v-if="formError" class="error-msg" role="alert" aria-live="assertive">{{ formError }}</p>

        <div class="form-actions">
          <button class="btn-ghost" @click="cancelForm">キャンセル</button>
          <button
            class="btn-primary"
            :disabled="submitting"
            :aria-busy="submitting"
            @click="onSubmit"
          >
            {{ submitting ? '保存中…' : '保存' }}
          </button>
        </div>
      </div>
    </div>

    <!-- Loading -->
    <p v-if="taskStore.loading" class="hint">読み込み中…</p>

    <!-- Empty state -->
    <div v-else-if="!filteredTasks.length" class="empty">
      <p>{{ statusFilter || priorityFilter || categoryFilter || keyword ? '条件に一致するタスクはありません。' : 'タスクがまだありません。' }}</p>
      <button v-if="!statusFilter && !priorityFilter && !categoryFilter && !keyword" class="btn-primary" @click="openCreate">最初のタスクを追加</button>
    </div>

    <!-- Task list -->
    <ul v-else class="task-list">
      <li v-for="task in filteredTasks" :key="task.taskId" class="task-card">
        <div class="task-header">
          <RouterLink
            class="task-title"
            :to="`/workspaces/${wsId}/tasks/${task.taskId}`"
          >{{ task.title }}</RouterLink>
          <span
            class="priority-badge"
            :style="{ background: PRIORITY_COLORS[task.priority] }"
            :aria-label="`優先度: ${task.priority}`"
          >{{ task.priority }}</span>
        </div>

        <p v-if="task.description" class="task-desc">{{ task.description }}</p>

        <div class="task-meta">
          <span v-if="task.dueDate" class="meta-item">📅 {{ formatDate(task.dueDate) }}</span>
          <span v-if="categoryName(task.categoryId)" class="meta-item cat">
            📂 {{ categoryName(task.categoryId) }}
          </span>
          <span
            v-for="tag in (task.tags ?? [])"
            :key="tag.tagId"
            class="tag-chip"
            :style="{ background: tag.color }"
          >{{ tag.name }}</span>
          <span
            v-for="a in (task.assignees ?? [])"
            :key="a.userId"
            class="assignee"
          >{{ a.displayName }}</span>
        </div>

        <div class="task-footer">
          <select
            :value="task.status"
            class="status-select"
            :aria-label="`${task.title} のステータス`"
            @change="onStatusChange(task, ($event.target as HTMLSelectElement).value as TaskStatus)"
          >
            <option v-for="(label, val) in STATUS_LABELS" :key="val" :value="val">{{ label }}</option>
          </select>
          <button class="btn-ghost small" :aria-label="`${task.title} を編集`" @click="openEdit(task)">編集</button>
          <button class="btn-ghost small" :aria-label="`${task.title} の詳細`" @click="router.push(`/workspaces/${wsId}/tasks/${task.taskId}`)">詳細</button>
          <button class="btn-danger small" :aria-label="`${task.title} を削除`" @click="onDelete(task)">削除</button>
        </div>
      </li>
    </ul>
  </div>
</template>

<style scoped>
/* ── Page header ── */
.header-row {
  display: flex;
  align-items: center;
  gap: 0.875rem;
  margin-bottom: 1.25rem;
}
.page-title {
  font-size: 1.375rem;
  font-weight: 700;
  margin: 0;
  flex: 1;
  color: var(--color-heading);
  letter-spacing: -0.02em;
}
.ws-status {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.75rem;
  color: var(--color-text);
}
.ws-status::before {
  content: '';
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #94a3b8;
}
.ws-status.connected { color: var(--success); }
.ws-status.connected::before { background: var(--success); }

/* ── Filters ── */
.filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 1.25rem;
  padding: 0.75rem 1rem;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg, 12px);
}
.filter-input {
  flex: 1;
  min-width: 150px;
  height: 32px;
  padding: 0 0.625rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md, 8px);
  background: var(--color-background);
  color: var(--color-heading);
  font-size: 0.8125rem;
  transition: border-color 0.15s;
}
.filter-input:focus { outline: none; border-color: var(--accent); }
.filter-select {
  height: 32px;
  padding: 0 0.5rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md, 8px);
  background: var(--color-background);
  color: var(--color-heading);
  font-size: 0.8125rem;
  cursor: pointer;
  transition: border-color 0.15s;
}
.filter-select:focus { outline: none; border-color: var(--accent); }
.my-tasks-check {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  font-size: 0.8125rem;
  font-weight: 500;
  color: var(--color-text);
  cursor: pointer;
  white-space: nowrap;
  padding: 0 0.25rem;
}
.my-tasks-check input[type="checkbox"] { accent-color: var(--accent); }

/* ── Task list ── */
.task-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 0.5rem; }

.task-card {
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg, 12px);
  padding: 0;
  background: var(--color-background-soft);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  transition: border-color 0.15s, box-shadow 0.15s;
  box-shadow: var(--shadow-sm);
}
.task-card:hover {
  border-color: var(--accent-border, #c5c7f5);
  box-shadow: var(--shadow-md);
}

.task-header {
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
  padding: 0.875rem 1rem 0.5rem;
}
.priority-badge {
  font-size: 0.675rem;
  font-weight: 700;
  padding: 0.2rem 0.5rem;
  border-radius: var(--radius-full, 9999px);
  color: #fff;
  flex-shrink: 0;
  margin-top: 1px;
  text-transform: uppercase;
  letter-spacing: 0.03em;
}

.task-desc {
  font-size: 0.8rem;
  color: var(--color-text);
  margin: 0;
  white-space: pre-wrap;
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  padding: 0 1rem;
}

.task-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem;
  align-items: center;
  padding: 0.375rem 1rem;
}
.meta-item { font-size: 0.75rem; color: var(--color-text); }
.cat {
  font-size: 0.75rem;
  color: #7c3aed;
  background: #f5f3ff;
  padding: 0.1rem 0.375rem;
  border-radius: var(--radius-sm);
  font-weight: 500;
}
.tag-chip {
  font-size: 0.675rem;
  font-weight: 600;
  padding: 0.15rem 0.45rem;
  border-radius: var(--radius-full);
  color: #fff;
}
.assignee {
  font-size: 0.7rem;
  padding: 0.15rem 0.45rem;
  border-radius: var(--radius-full);
  background: var(--color-background-mute);
  border: 1px solid var(--color-border);
  color: var(--color-text);
  font-weight: 500;
}

.task-footer {
  display: flex;
  gap: 0.375rem;
  align-items: center;
  padding: 0.5rem 1rem;
  border-top: 1px solid var(--color-border);
  background: var(--color-background);
}
.status-select {
  height: 28px;
  padding: 0 0.5rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md, 8px);
  background: var(--color-background-soft);
  color: var(--color-heading);
  font-size: 0.775rem;
  font-weight: 500;
  cursor: pointer;
  flex: 1;
  max-width: 130px;
}
.status-select:focus { outline: none; border-color: var(--accent); }

/* ── Modal ── */
.modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(14,17,32,0.55);
  backdrop-filter: blur(3px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 100;
  padding: 1rem;
}
.modal {
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-xl, 16px);
  padding: 1.5rem;
  width: 100%;
  max-width: 540px;
  max-height: 90vh;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 0.875rem;
  box-shadow: var(--shadow-lg);
}
.modal-title {
  font-size: 1rem;
  font-weight: 700;
  color: var(--color-heading);
  letter-spacing: -0.01em;
}

/* ── Form fields ── */
.field { display: flex; flex-direction: column; gap: 0.3rem; }
.field label { font-size: 0.8rem; font-weight: 600; color: var(--color-heading); }
.field input, .field textarea, .field select {
  padding: 0.45rem 0.625rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md, 8px);
  background: var(--color-background);
  color: var(--color-heading);
  font-size: 0.875rem;
  font-family: inherit;
  transition: border-color 0.15s, box-shadow 0.15s;
}
.field input:focus, .field textarea:focus, .field select:focus {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 3px rgba(91,95,222,0.10);
}
.field textarea { resize: vertical; min-height: 72px; }
.field-row { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 0.75rem; }
.form-actions { display: flex; justify-content: flex-end; gap: 0.5rem; margin-top: 0.25rem; }

/* ── Chip selector ── */
.chip-selector { display: flex; flex-wrap: wrap; gap: 0.375rem; }
.chip-btn {
  padding: 0.2rem 0.625rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-full);
  background: var(--color-background-mute);
  color: var(--color-text);
  font-size: 0.775rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.12s;
}
.chip-btn:hover { border-color: var(--accent); color: var(--accent); }
.chip-btn.selected { color: #fff; border-color: var(--accent); background: var(--accent); }

/* ── States ── */
.hint { color: var(--color-text); font-size: 0.875rem; padding: 1rem 0; }
.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.625rem;
  padding: 4rem 2rem;
  color: var(--color-text);
  text-align: center;
}
.empty p { font-size: 0.875rem; }
.empty button { margin-top: 0.5rem; }
.error-msg { color: var(--danger); font-size: 0.8125rem; }

/* ── Buttons ── */
.btn-primary {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.375rem;
  height: 36px;
  padding: 0 0.875rem;
  background: var(--accent);
  color: #fff;
  border: none;
  border-radius: var(--radius-md, 8px);
  font-size: 0.8375rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s, transform 0.1s;
  box-shadow: 0 1px 4px rgba(91,95,222,0.25);
  white-space: nowrap;
}
.btn-primary:hover:not(:disabled) { background: var(--accent-hover); }
.btn-primary:active:not(:disabled) { transform: scale(0.97); }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }

.btn-ghost {
  display: inline-flex;
  align-items: center;
  height: 28px;
  padding: 0 0.625rem;
  background: transparent;
  color: var(--color-text);
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md, 8px);
  font-size: 0.775rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.12s;
}
.btn-ghost:hover { background: var(--color-background-mute); border-color: var(--color-border-hover); color: var(--color-heading); }

.btn-danger {
  display: inline-flex;
  align-items: center;
  height: 28px;
  padding: 0 0.625rem;
  background: transparent;
  color: var(--danger);
  border: 1.5px solid rgba(239,68,68,0.3);
  border-radius: var(--radius-md, 8px);
  font-size: 0.775rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.12s;
}
.btn-danger:hover { background: var(--danger-light, #fef2f2); border-color: var(--danger); }

.small { font-size: 0.775rem; height: 28px; padding: 0 0.5rem; }

/* Screen-reader only */
.sr-only {
  position: absolute; width: 1px; height: 1px; padding: 0;
  margin: -1px; overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; border: 0;
}

/* Task title (RouterLink) */
.task-title {
  font-size: 0.9rem;
  font-weight: 600;
  flex: 1;
  color: var(--color-heading);
  text-decoration: none;
  line-height: 1.4;
  min-width: 0;
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}
.task-title:hover { color: var(--accent); }
</style>
