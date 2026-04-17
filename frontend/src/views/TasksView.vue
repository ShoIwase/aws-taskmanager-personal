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
.header-row { display: flex; align-items: center; gap: 0.75rem; margin-bottom: 1rem; }
.page-title { font-size: 1.25rem; font-weight: 700; margin: 0; flex: 1; color: var(--color-heading); }
.ws-status { font-size: 0.75rem; color: #9e9e9e; }
.ws-status.connected { color: #4caf50; }

.filters { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-bottom: 1rem; }
.filter-input {
  flex: 1;
  min-width: 160px;
  padding: 0.4rem 0.6rem;
  border: 1px solid var(--color-border);
  border-radius: 4px;
  background: var(--color-background-soft);
  color: var(--color-text);
  font-size: 0.85rem;
}
.filter-select {
  padding: 0.4rem 0.6rem;
  border: 1px solid var(--color-border);
  border-radius: 4px;
  background: var(--color-background-soft);
  color: var(--color-text);
  font-size: 0.85rem;
}
.my-tasks-check {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.85rem;
  color: var(--color-text);
  cursor: pointer;
  white-space: nowrap;
}

.task-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 0.75rem; }
.task-card {
  border: 1px solid var(--color-border);
  border-radius: 8px;
  padding: 0.9rem 1rem;
  background: var(--color-background-soft);
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}
.task-header { display: flex; align-items: flex-start; gap: 0.5rem; }
/* .task-title は RouterLink に変更したため下部の定義で上書きされる */
.priority-badge { font-size: 0.7rem; padding: 0.15rem 0.4rem; border-radius: 3px; color: #fff; flex-shrink: 0; }
.task-desc { font-size: 0.8rem; color: var(--color-text); margin: 0; white-space: pre-wrap;
             overflow: hidden; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
.task-meta { display: flex; flex-wrap: wrap; gap: 0.4rem; align-items: center; }
.meta-item { font-size: 0.75rem; color: var(--color-text); }
.cat { color: #7c3aed; }
.tag-chip { font-size: 0.7rem; padding: 0.1rem 0.4rem; border-radius: 3px; color: #fff; }
.assignee {
  font-size: 0.7rem;
  padding: 0.1rem 0.4rem;
  border-radius: 3px;
  background: var(--color-background-mute);
  border: 1px solid var(--color-border);
  color: var(--color-text);
}

.task-footer { display: flex; gap: 0.5rem; align-items: center; margin-top: 0.25rem; }
.status-select {
  padding: 0.3rem 0.5rem;
  border: 1px solid var(--color-border);
  border-radius: 4px;
  background: var(--color-background);
  color: var(--color-text);
  font-size: 0.8rem;
}

/* Modal */
.modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 100;
  padding: 1rem;
}
.modal {
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: 8px;
  padding: 1.5rem;
  width: 100%;
  max-width: 520px;
  max-height: 90vh;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.modal-title { font-size: 1rem; font-weight: 700; margin: 0; color: var(--color-heading); }
.field { display: flex; flex-direction: column; gap: 0.25rem; }
.field label { font-size: 0.8rem; font-weight: 500; color: var(--color-heading); }
.field input, .field textarea, .field select {
  padding: 0.4rem 0.6rem;
  border: 1px solid var(--color-border);
  border-radius: 4px;
  background: var(--color-background);
  color: var(--color-text);
  font-size: 0.875rem;
  font-family: inherit;
}
.field input:focus, .field textarea:focus, .field select:focus { outline: 2px solid #4f81ff; outline-offset: 1px; }
.field-row { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 0.75rem; }
.form-actions { display: flex; justify-content: flex-end; gap: 0.5rem; }

.chip-selector { display: flex; flex-wrap: wrap; gap: 0.35rem; }
.chip-btn {
  padding: 0.2rem 0.55rem;
  border: 1px solid var(--color-border);
  border-radius: 99px;
  background: var(--color-background-mute);
  color: var(--color-text);
  font-size: 0.75rem;
  cursor: pointer;
  transition: all 0.1s;
}
.chip-btn.selected { color: #fff; border-color: #4f81ff; background: #4f81ff; }

.hint { color: var(--color-text); font-size: 0.875rem; }
.empty { text-align: center; padding: 3rem 0; color: var(--color-text); }
.empty button { margin-top: 1rem; }
.error-msg { color: #e05252; font-size: 0.875rem; margin: 0; }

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

/* Screen-reader only */
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

/* task-title is now a RouterLink */
.task-title {
  font-size: 0.95rem;
  font-weight: 600;
  flex: 1;
  color: #4f81ff;
  text-decoration: underline;
}
</style>
