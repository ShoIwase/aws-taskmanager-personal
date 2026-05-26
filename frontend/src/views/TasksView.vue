<script setup lang="ts">
import { ref, onMounted, computed, nextTick, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useTaskStore } from '@/stores/task'
import { useWorkspaceStore } from '@/stores/workspace'
import { useAuthStore } from '@/stores/auth'
import { useWebSocket } from '@/composables/useWebSocket'
import KanbanBoard from '@/components/KanbanBoard.vue'
import type { Task, TaskStatus, TaskPriority } from '@/api/types'

const route   = useRoute()
const router  = useRouter()
const wsId    = route.params.wsId as string

const taskStore = useTaskStore()
const wsStore   = useWorkspaceStore()
const authStore = useAuthStore()
const { connect, connected } = useWebSocket(wsId)

// ── View mode ──────────────────────────────────────────────────────────────────
const viewMode    = ref<'list' | 'grouped' | 'tree' | 'kanban'>('list')
const showFilters = ref(
  !!(route.query.status || route.query.priority || route.query.category || route.query.mine || route.query.archived)
)

// ── Filters (URL-persisted) ────────────────────────────────────────────────────
const statusFilter   = ref<TaskStatus | ''>((route.query.status as TaskStatus) || '')
const priorityFilter = ref<TaskPriority | ''>((route.query.priority as TaskPriority) || '')
const categoryFilter = ref((route.query.category as string) || '')
const keyword        = ref((route.query.q as string) || '')
const myTasksOnly    = ref(route.query.mine === '1')
const showArchived   = ref(route.query.archived === '1')
const sortOrder      = ref<'created_desc' | 'created_asc' | 'due_asc' | 'due_desc'>(
  (route.query.sort as 'created_desc' | 'created_asc' | 'due_asc' | 'due_desc') || 'created_desc'
)

watch([statusFilter, priorityFilter, categoryFilter, keyword, myTasksOnly, showArchived, sortOrder], () => {
  const q: Record<string, string> = {}
  if (statusFilter.value)   q.status   = statusFilter.value
  if (priorityFilter.value) q.priority = priorityFilter.value
  if (categoryFilter.value) q.category = categoryFilter.value
  if (keyword.value)        q.q        = keyword.value
  if (myTasksOnly.value)    q.mine     = '1'
  if (showArchived.value)   q.archived = '1'
  if (sortOrder.value !== 'created_desc') q.sort = sortOrder.value
  router.replace({ query: q })
}, { flush: 'post' })

// ── Bulk selection ────────────────────────────────────────────────────────────
const selectedIds   = ref(new Set<string>())
const bulkStatus    = ref<TaskStatus | ''>('')
const bulkActing    = ref(false)
const showBulkBar   = computed(() => selectedIds.value.size > 0)

function toggleSelect(taskId: string) {
  if (selectedIds.value.has(taskId)) selectedIds.value.delete(taskId)
  else selectedIds.value.add(taskId)
}
function selectAll() {
  filteredTasks.value.forEach(t => selectedIds.value.add(t.taskId))
}
function clearSelection() {
  selectedIds.value.clear()
  bulkStatus.value = ''
}

async function applyBulkStatus() {
  if (!bulkStatus.value || !selectedIds.value.size) return
  bulkActing.value = true
  try {
    await Promise.all(
      [...selectedIds.value].map(id => taskStore.update(wsId, id, { status: bulkStatus.value as TaskStatus }))
    )
    clearSelection()
  } finally {
    bulkActing.value = false
  }
}

async function bulkDelete() {
  if (!selectedIds.value.size) return
  if (!confirm(`選択した ${selectedIds.value.size} 件のタスクを削除しますか？`)) return
  bulkActing.value = true
  try {
    await Promise.all([...selectedIds.value].map(id => taskStore.remove(wsId, id)))
    clearSelection()
  } finally {
    bulkActing.value = false
  }
}

// ── Form state ─────────────────────────────────────────────────────────────────
const showForm    = ref(false)
const editingTask = ref<Task | null>(null)

const form = ref({
  title:       '',
  description: '',
  status:      'todo' as TaskStatus,
  priority:    'medium' as TaskPriority,
  dueDate:     '',
  reminderAt:  '',
  categoryId:  '',
  tagIds:      [] as string[],
  assigneeIds: [] as string[],
})
const formError   = ref('')
const submitting  = ref(false)
const titleInputRef = ref<HTMLInputElement | null>(null)

// ── Templates (localStorage) ───────────────────────────────────────────────────
interface TaskTemplate { name: string; form: typeof form.value }
const TEMPLATE_KEY  = `tm_templates_${wsId}`
const templates     = ref<TaskTemplate[]>(JSON.parse(localStorage.getItem(TEMPLATE_KEY) ?? '[]'))
const showTemplates = ref(false)
const templateName  = ref('')

function saveTemplate() {
  if (!templateName.value.trim()) return
  const t: TaskTemplate = { name: templateName.value.trim(), form: { ...form.value } }
  templates.value = [...templates.value, t]
  localStorage.setItem(TEMPLATE_KEY, JSON.stringify(templates.value))
  templateName.value = ''
  showTemplates.value = false
}

function loadTemplate(t: TaskTemplate) {
  form.value = { ...t.form }
  showTemplates.value = false
}

function deleteTemplate(i: number) {
  templates.value.splice(i, 1)
  localStorage.setItem(TEMPLATE_KEY, JSON.stringify(templates.value))
}

// ── Lifecycle ──────────────────────────────────────────────────────────────────
onMounted(async () => {
  await wsStore.select(wsId)
  await Promise.all([
    taskStore.fetchAll(wsId),
    wsStore.fetchCategories(wsId),
    wsStore.fetchTags(wsId),
    wsStore.fetchMembers(wsId),
  ])
  // サブタスクを持つタスクをデフォルト展開
  const parentIds = new Set(taskStore.list.filter(t => t.parentId).map(t => t.parentId!))
  parentIds.forEach(id => expandedSubtasks.value.add(id))
  connect()
})

// ── Computed ───────────────────────────────────────────────────────────────────
const topLevelTasks = computed(() => taskStore.list.filter(t => !t.parentId))

const ARCHIVE_CUTOFF_SEC = 7 * 24 * 3600

const filteredTasks = computed(() => {
  let tasks = topLevelTasks.value

  // 完了・キャンセルから1週間経ったタスクはデフォルト非表示
  // ステータスフィルターで done/cancelled を明示指定した場合、または showArchived 時は全件表示
  if (!showArchived.value && !['done', 'cancelled'].includes(statusFilter.value)) {
    const cutoff = Date.now() / 1000 - ARCHIVE_CUTOFF_SEC
    tasks = tasks.filter(t =>
      (t.status !== 'done' && t.status !== 'cancelled') ||
      t.updatedAt > cutoff
    )
  }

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
      default:             return b.createdAt - a.createdAt
    }
  })
})

const hasActiveFilters = computed(() =>
  !!(statusFilter.value || priorityFilter.value || categoryFilter.value || keyword.value || myTasksOnly.value || showArchived.value)
)

const workspaceName = computed(() => wsStore.current?.name ?? 'ワークスペース')

// ── Form helpers ───────────────────────────────────────────────────────────────
function resetForm() {
  form.value = { title: '', description: '', status: 'todo', priority: 'medium', dueDate: '', reminderAt: '', categoryId: '', tagIds: [], assigneeIds: [] }
  formError.value = ''
}

function openCreate() {
  editingTask.value = null
  resetForm()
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
    dueDate:     task.dueDate ? toLocalDateTimeStr(task.dueDate).slice(0, 10) : '',
    reminderAt:  task.reminderAt ? toLocalDateTimeStr(task.reminderAt) : '',
    categoryId:  task.categoryId ?? '',
    tagIds:      (task.tags ?? []).map(t => t.tagId),
    assigneeIds: (task.assignees ?? []).map(a => a.userId),
  }
  formError.value = ''
  showForm.value  = true
  nextTick(() => titleInputRef.value?.focus())
}

function cancelForm() { showForm.value = false; editingTask.value = null; showTemplates.value = false }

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
  if (submitting.value) return
  if (!form.value.title.trim()) { formError.value = 'タイトルは必須です'; return }
  if (form.value.status === 'done' && editingTask.value) {
    const incomplete = getSubtasks(editingTask.value.taskId).filter(s => s.status !== 'done' && s.status !== 'cancelled')
    if (incomplete.length > 0) {
      formError.value = `未完了のサブタスクが${incomplete.length}件あります。すべて完了またはキャンセルにしてください。`
      return
    }
  }
  submitting.value = true
  formError.value  = ''
  const dueDate    = form.value.dueDate    ? Math.floor(new Date(form.value.dueDate).getTime() / 1000)    : undefined
  const reminderAt = form.value.reminderAt ? Math.floor(new Date(form.value.reminderAt).getTime() / 1000) : undefined
  const payload = {
    title:       form.value.title.trim(),
    description: form.value.description.trim() || undefined,
    status:      form.value.status,
    priority:    form.value.priority,
    dueDate,
    reminderAt,
    categoryId:  form.value.categoryId || undefined,
    tagIds:      form.value.tagIds,
    assigneeIds: form.value.assigneeIds,
  }
  try {
    if (editingTask.value) await taskStore.update(wsId, editingTask.value.taskId, payload)
    else await taskStore.create(wsId, payload)
    cancelForm()
  } catch (e: unknown) {
    formError.value = e instanceof Error ? e.message : '保存に失敗しました'
  } finally {
    submitting.value = false
  }
}

async function onStatusChange(task: Task, status: TaskStatus) {
  if (status === 'done') {
    const incomplete = getSubtasks(task.taskId).filter(s => s.status !== 'done' && s.status !== 'cancelled')
    if (incomplete.length > 0) {
      alert(`「${task.title}」に未完了のサブタスクが${incomplete.length}件あります。\nすべて完了またはキャンセルにしてください。`)
      return
    }
  }
  await taskStore.update(wsId, task.taskId, { status })
}

async function onDelete(task: Task) {
  if (!confirm(`「${task.title}」を削除しますか？`)) return
  await taskStore.remove(wsId, task.taskId)
}

// ── Duplicate ─────────────────────────────────────────────────────────────────
async function duplicateTask(task: Task) {
  await taskStore.create(wsId, {
    title:       `${task.title} (コピー)`,
    description: task.description,
    status:      'todo',
    priority:    task.priority,
    dueDate:     task.dueDate,
    categoryId:  task.categoryId,
    tagIds:      (task.tags ?? []).map(t => t.tagId),
    assigneeIds: (task.assignees ?? []).map(a => a.userId),
  })
}

function clearFilters() {
  statusFilter.value = ''; priorityFilter.value = ''; categoryFilter.value = ''
  keyword.value = ''; myTasksOnly.value = false; showArchived.value = false
}

// ── UI helpers ─────────────────────────────────────────────────────────────────
const STATUS_LABELS: Record<TaskStatus, string> = {
  todo: '未着手', in_progress: '進行中', in_review: 'レビュー中', done: '完了', cancelled: 'キャンセル',
}
const STATUS_STYLES: Record<TaskStatus, { background: string; color: string }> = {
  todo:        { background: '#f1f5f9', color: '#64748b' },
  in_progress: { background: '#eff6ff', color: '#2563eb' },
  in_review:   { background: '#f5f3ff', color: '#7c3aed' },
  done:        { background: '#f0fdf4', color: '#16a34a' },
  cancelled:   { background: '#fef2f2', color: '#dc2626' },
}
const PRIORITY_LABELS: Record<TaskPriority, string> = {
  none: '-', low: '低', medium: '中', high: '高', urgent: '緊急',
}
const PRIORITY_COLORS: Record<TaskPriority, string> = {
  none: '#94a3b8', low: '#22c55e', medium: '#f59e0b', high: '#ef4444', urgent: '#b91c1c',
}

function formatDate(ts: number | null | undefined) {
  if (!ts) return ''
  return new Date(ts * 1000).toLocaleDateString('ja-JP', { month: 'short', day: 'numeric' })
}

function toLocalDateTimeStr(ts: number): string {
  const d = new Date(ts * 1000)
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`
}
function isOverdue(ts: number | null | undefined) {
  return !!ts && ts * 1000 < Date.now()
}
function categoryName(catId: string | undefined) {
  if (!catId) return null
  return wsStore.catList.find(c => c.categoryId === catId)?.name ?? null
}

// ── Subtask helpers ────────────────────────────────────────────────────────────
function getSubtasks(taskId: string) {
  return taskStore.list.filter(t => t.parentId === taskId)
}
function subtaskCount(taskId: string) {
  return getSubtasks(taskId).length
}
function subtasksDoneCount(taskId: string) {
  return getSubtasks(taskId).filter(t => t.status === 'done').length
}

const expandedSubtasks = ref(new Set<string>())
function toggleSubtasks(taskId: string) {
  if (expandedSubtasks.value.has(taskId)) expandedSubtasks.value.delete(taskId)
  else expandedSubtasks.value.add(taskId)
}
const hasAnySubtasks = computed(() => topLevelTasks.value.some(t => subtaskCount(t.taskId) > 0))
const allExpanded    = computed(() => topLevelTasks.value.filter(t => subtaskCount(t.taskId) > 0).every(t => expandedSubtasks.value.has(t.taskId)))
function toggleAllSubtasks() {
  if (allExpanded.value) {
    expandedSubtasks.value.clear()
  } else {
    topLevelTasks.value.filter(t => subtaskCount(t.taskId) > 0).forEach(t => expandedSubtasks.value.add(t.taskId))
  }
}

// ── Grouped view ───────────────────────────────────────────────────────────────
const collapsedGroups = ref(new Set<string>())

function toggleGroup(key: string) {
  if (collapsedGroups.value.has(key)) collapsedGroups.value.delete(key)
  else collapsedGroups.value.add(key)
}

const orderedGroups = computed(() => {
  const map = new Map<string, Task[]>()
  for (const task of filteredTasks.value) {
    const key = task.categoryId ?? '__none__'
    if (!map.has(key)) map.set(key, [])
    map.get(key)!.push(task)
  }
  const result: Array<{ key: string; name: string; tasks: Task[] }> = []
  for (const cat of wsStore.catList) {
    const tasks = map.get(cat.categoryId)
    if (tasks?.length) result.push({ key: cat.categoryId, name: cat.name, tasks })
  }
  const uncategorized = map.get('__none__')
  if (uncategorized?.length) result.push({ key: '__none__', name: 'カテゴリなし', tasks: uncategorized })
  return result
})

const flatTree = computed(() => {
  const rows: { task: Task; depth: number }[] = []
  function walk(tasks: Task[], depth: number) {
    for (const task of tasks) {
      rows.push({ task, depth })
      const children = getSubtasks(task.taskId)
      if (children.length) walk(children, depth + 1)
    }
  }
  walk(filteredTasks.value, 0)
  return rows
})
</script>

<template>
  <div class="page" :class="{ 'kanban-mode': viewMode === 'kanban' }">
    <!-- ── Page header ── -->
    <div class="page-header">
      <div class="header-left">
        <h1 class="page-title">{{ workspaceName }}</h1>
        <span class="ws-badge" :class="{ connected }">
          <span class="ws-dot"></span>
          {{ connected ? 'リアルタイム' : 'オフライン' }}
        </span>
      </div>
      <div class="header-right">
        <div class="view-toggle" role="group" aria-label="表示切替">
          <button class="toggle-btn" :class="{ active: viewMode === 'list' }" title="リスト" @click="viewMode = 'list'">
            <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/>
              <line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/>
              <line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/>
            </svg>
          </button>
          <button class="toggle-btn" :class="{ active: viewMode === 'grouped' }" title="カテゴリグループ" @click="viewMode = 'grouped'">
            <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path d="M3 5h18M3 10h12M3 15h18M3 20h12"/>
            </svg>
          </button>
          <button class="toggle-btn" :class="{ active: viewMode === 'tree' }" title="ツリー" @click="viewMode = 'tree'">
            <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <line x1="6" y1="3" x2="6" y2="21"/>
              <polyline points="6 7 10 7"/><polyline points="6 12 14 12"/><polyline points="6 17 10 17"/>
            </svg>
          </button>
          <button class="toggle-btn" :class="{ active: viewMode === 'kanban' }" title="カンバン" @click="viewMode = 'kanban'">
            <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <rect x="3" y="3" width="5" height="18" rx="1"/><rect x="10" y="3" width="5" height="12" rx="1"/>
              <rect x="17" y="3" width="5" height="15" rx="1"/>
            </svg>
          </button>
        </div>
        <button class="btn-primary" @click="openCreate">
          <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
            <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
          </svg>
          タスクを追加
        </button>
      </div>
    </div>

    <!-- ── Toolbar: search + filter toggle + results ── -->
    <div class="toolbar">
      <div class="search-wrap">
        <svg class="search-icon" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
        </svg>
        <input v-model="keyword" type="text" placeholder="タスクを検索…" class="search-input" />
        <button v-if="keyword" class="search-clear" @click="keyword = ''" aria-label="クリア">
          <svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
            <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
          </svg>
        </button>
      </div>

      <button
        class="filter-toggle"
        :class="{ active: showFilters || hasActiveFilters }"
        @click="showFilters = !showFilters"
      >
        <svg width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/>
        </svg>
        フィルター
        <span v-if="hasActiveFilters" class="filter-badge">
          {{ [statusFilter,priorityFilter,categoryFilter,myTasksOnly?'1':'',showArchived?'1':''].filter(Boolean).length }}
        </span>
      </button>

      <div class="toolbar-right">
        <label v-if="viewMode === 'list' && filteredTasks.length" class="select-all-wrap">
          <input
            type="checkbox"
            class="select-all-cb"
            :checked="selectedIds.size === filteredTasks.length && filteredTasks.length > 0"
            :indeterminate="selectedIds.size > 0 && selectedIds.size < filteredTasks.length"
            @change="selectedIds.size === filteredTasks.length ? clearSelection() : selectAll()"
          />
        </label>
        <span class="results-count">
          <span class="count-num">{{ filteredTasks.length }}</span>
          <span class="count-sep"> / {{ topLevelTasks.length }}件</span>
        </span>
        <button
          v-if="hasAnySubtasks && viewMode !== 'kanban'"
          class="expand-all-btn"
          :title="allExpanded ? 'すべて折りたたむ' : 'すべて展開'"
          @click="toggleAllSubtasks"
        >
          <svg v-if="allExpanded" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <polyline points="18 15 12 9 6 15"/>
          </svg>
          <svg v-else width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <polyline points="6 9 12 15 18 9"/>
          </svg>
        </button>
        <button v-if="hasActiveFilters" class="clear-btn" @click="clearFilters">
          <svg width="11" height="11" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
            <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
          </svg>
          クリア
        </button>
      </div>
    </div>

    <!-- ── Collapsible filter panel ── -->
    <Transition name="filter-slide">
      <div v-if="showFilters" class="filter-panel">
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
          <option value="low">低</option>
          <option value="medium">中</option>
          <option value="high">高</option>
          <option value="urgent">緊急</option>
        </select>
        <select v-if="wsStore.catList.length" v-model="categoryFilter" class="filter-select">
          <option value="">すべてのカテゴリ</option>
          <option v-for="c in wsStore.catList" :key="c.categoryId" :value="c.categoryId">{{ c.name }}</option>
        </select>
        <select v-model="sortOrder" class="filter-select">
          <option value="created_desc">新しい順</option>
          <option value="created_asc">古い順</option>
          <option value="due_asc">期限 近い順</option>
          <option value="due_desc">期限 遠い順</option>
        </select>
        <label class="my-tasks-toggle">
          <input v-model="myTasksOnly" type="checkbox" />
          自分のみ
        </label>
        <label class="my-tasks-toggle">
          <input v-model="showArchived" type="checkbox" />
          完了・キャンセル済みを表示
        </label>
      </div>
    </Transition>

    <!-- ── Bulk action bar ── -->
    <Transition name="bulk-slide">
      <div v-if="showBulkBar" class="bulk-bar">
        <span class="bulk-count">{{ selectedIds.size }}件選択中</span>
        <select v-model="bulkStatus" class="bulk-select">
          <option value="">ステータスを変更…</option>
          <option v-for="(label, val) in STATUS_LABELS" :key="val" :value="val">{{ label }}</option>
        </select>
        <button class="btn-primary sm" :disabled="!bulkStatus || bulkActing" @click="applyBulkStatus">適用</button>
        <button class="btn-danger-ghost sm" :disabled="bulkActing" @click="bulkDelete">
          <svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <polyline points="3 6 5 6 21 6"/>
            <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a1 1 0 011-1h4a1 1 0 011 1v2"/>
          </svg>
          削除
        </button>
        <button class="btn-ghost sm" @click="clearSelection">解除</button>
      </div>
    </Transition>

    <!-- ── Task form modal ── -->
    <div v-if="showForm" class="modal-backdrop" @click.self="cancelForm">
      <div class="modal" role="dialog" :aria-modal="true">
        <div class="modal-header">
          <h2 class="modal-title">{{ editingTask ? 'タスクを編集' : '新しいタスク' }}</h2>
          <div class="modal-header-actions">
            <div class="template-wrap" v-if="!editingTask">
              <button class="btn-ghost sm" @click="showTemplates = !showTemplates">
                テンプレート
                <svg width="11" height="11" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                  <polyline :points="showTemplates ? '18 15 12 9 6 15' : '6 9 12 15 18 9'"/>
                </svg>
              </button>
              <div v-if="showTemplates" class="template-dropdown">
                <div v-if="templates.length" class="template-list">
                  <div v-for="(t, i) in templates" :key="i" class="template-item">
                    <button class="template-name" @click="loadTemplate(t)">{{ t.name }}</button>
                    <button class="template-del" @click="deleteTemplate(i)" title="削除">×</button>
                  </div>
                </div>
                <p v-else class="template-empty">テンプレートなし</p>
                <div class="template-save">
                  <input v-model="templateName" placeholder="テンプレート名…" class="template-input" @keyup.enter="!$event.isComposing && saveTemplate()" />
                  <button class="btn-primary sm" :disabled="!templateName.trim()" @click="saveTemplate">保存</button>
                </div>
              </div>
            </div>
            <button class="modal-close" @click="cancelForm" aria-label="閉じる">
              <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
              </svg>
            </button>
          </div>
        </div>

        <div class="modal-body">
          <div class="field">
            <label for="task-title">タイトル <span class="required">*</span></label>
            <input id="task-title" ref="titleInputRef" v-model="form.title" type="text" maxlength="200" placeholder="タスク名を入力" autocomplete="off" />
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
                <option value="none">なし</option>
                <option value="low">低</option>
                <option value="medium">中</option>
                <option value="high">高</option>
                <option value="urgent">緊急</option>
              </select>
            </div>
          </div>
          <div class="field-row">
            <div class="field">
              <label>期限</label>
              <input v-model="form.dueDate" type="date" />
            </div>
            <div class="field">
              <label>リマインダー <span class="field-hint">（Discord通知）</span></label>
              <input v-model="form.reminderAt" type="datetime-local" step="300" />
            </div>
          </div>
          <div v-if="wsStore.catList.length" class="field">
            <label>カテゴリ</label>
            <select v-model="form.categoryId">
              <option value="">なし</option>
              <option v-for="c in wsStore.catList" :key="c.categoryId" :value="c.categoryId">{{ c.name }}</option>
            </select>
          </div>
          <div v-if="wsStore.tagList.length" class="field">
            <label>タグ</label>
            <div class="chip-selector">
              <button
                v-for="tag in wsStore.tagList" :key="tag.tagId"
                type="button" class="chip-btn"
                :class="{ selected: form.tagIds.includes(tag.tagId) }"
                :style="form.tagIds.includes(tag.tagId) ? { background: tag.color, borderColor: tag.color, color: '#fff' } : {}"
                @click="toggleTag(tag.tagId)"
              >{{ tag.name }}</button>
            </div>
          </div>
          <div v-if="wsStore.memberList.length" class="field">
            <label>担当者</label>
            <div class="chip-selector">
              <button
                v-for="m in wsStore.memberList" :key="m.userId"
                type="button" class="chip-btn"
                :class="{ selected: form.assigneeIds.includes(m.userId) }"
                @click="toggleAssignee(m.userId)"
              >{{ m.displayName || m.email }}</button>
            </div>
          </div>
          <p v-if="formError" class="error-msg" role="alert">{{ formError }}</p>
        </div>

        <div class="modal-footer">
          <button class="btn-ghost" @click="cancelForm">キャンセル</button>
          <button class="btn-primary" :disabled="submitting" @click="onSubmit">
            {{ submitting ? '保存中…' : '保存' }}
          </button>
        </div>
      </div>
    </div>

    <!-- ── Kanban view ── -->
    <KanbanBoard
      v-if="viewMode === 'kanban'"
      :tasks="filteredTasks"
      :ws-id="wsId"
      :loading="taskStore.loading"
      @status-change="(task, status) => onStatusChange(task, status)"
      @edit="openEdit"
      @delete="onDelete"
      @open="task => router.push(`/workspaces/${wsId}/tasks/${task.taskId}`)"
    />

    <template v-else>
      <!-- Loading -->
      <div v-if="taskStore.loading" class="skeleton-list">
        <div v-for="i in 4" :key="i" class="skeleton-card"></div>
      </div>

      <!-- ── Flat list view ── -->
      <template v-else-if="viewMode === 'list'">
        <div v-if="!filteredTasks.length" class="empty-state">
          <div class="empty-icon">
            <svg width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
              <polyline points="9 11 12 14 22 4"/>
              <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
            </svg>
          </div>
          <p class="empty-title">{{ hasActiveFilters ? '条件に一致するタスクがありません' : 'タスクがまだありません' }}</p>
          <p class="empty-desc">{{ hasActiveFilters ? 'フィルターを変更するか、クリアしてみてください' : 'タスクを追加してプロジェクトを開始しましょう' }}</p>
          <button v-if="hasActiveFilters" class="btn-ghost" @click="clearFilters">フィルターをクリア</button>
          <button v-else class="btn-primary" @click="openCreate">最初のタスクを追加</button>
        </div>

        <!-- Task list -->
        <ul v-else class="task-list" :class="{ 'bulk-active': showBulkBar }">
        <template v-for="task in filteredTasks" :key="task.taskId">
        <li
          class="task-card"
          :class="{ selected: selectedIds.has(task.taskId) }"
          role="button"
          tabindex="0"
          @click="router.push(`/workspaces/${wsId}/tasks/${task.taskId}`)"
          @keydown.enter="router.push(`/workspaces/${wsId}/tasks/${task.taskId}`)"
        >
          <div class="card-check" @click.stop>
            <input
              type="checkbox"
              :checked="selectedIds.has(task.taskId)"
              :aria-label="`${task.title} を選択`"
              @change="toggleSelect(task.taskId)"
            />
          </div>

          <div class="priority-stripe" :style="{ background: PRIORITY_COLORS[task.priority] }"></div>

          <div class="task-body">
            <div class="task-top">
              <span class="task-title">{{ task.title }}</span>
              <div class="task-right">
                <div class="status-wrap" @click.stop>
                  <span class="status-chip" :style="STATUS_STYLES[task.status]">{{ STATUS_LABELS[task.status] }}</span>
                  <select
                    class="status-overlay"
                    :value="task.status"
                    :aria-label="`${task.title} のステータスを変更`"
                    @change="onStatusChange(task, ($event.target as HTMLSelectElement).value as TaskStatus)"
                  >
                    <option v-for="(label, val) in STATUS_LABELS" :key="val" :value="val">{{ label }}</option>
                  </select>
                </div>
                <div class="card-actions" @click.stop>
                  <button class="icon-btn" title="編集" @click="openEdit(task)">
                    <svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/>
                      <path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/>
                    </svg>
                  </button>
                  <button class="icon-btn" title="複製" @click="duplicateTask(task)">
                    <svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <rect x="9" y="9" width="13" height="13" rx="2"/>
                      <path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1"/>
                    </svg>
                  </button>
                  <button class="icon-btn danger" title="削除" @click="onDelete(task)">
                    <svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <polyline points="3 6 5 6 21 6"/>
                      <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a1 1 0 011-1h4a1 1 0 011 1v2"/>
                    </svg>
                  </button>
                </div>
              </div>
            </div>

            <div class="task-meta">
              <span v-if="task.dueDate" class="meta-tag" :class="{ overdue: isOverdue(task.dueDate) }">
                <svg width="10" height="10" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                  <rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/>
                  <line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>
                </svg>
                {{ formatDate(task.dueDate) }}
                <span v-if="isOverdue(task.dueDate)" class="overdue-badge">超過</span>
              </span>
              <span v-if="task.reminderAt" class="meta-tag reminder-tag">
                <svg width="10" height="10" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                  <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/>
                  <path d="M13.73 21a2 2 0 0 1-3.46 0"/>
                </svg>
                {{ formatDate(task.reminderAt) }}
              </span>
              <span v-if="task.priority !== 'none'" class="priority-tag" :style="{ color: PRIORITY_COLORS[task.priority] }">
                <span class="priority-dot" :style="{ background: PRIORITY_COLORS[task.priority] }"></span>
                {{ PRIORITY_LABELS[task.priority] }}
              </span>
              <span v-if="categoryName(task.categoryId)" class="cat-tag">{{ categoryName(task.categoryId) }}</span>
              <span v-for="tag in (task.tags ?? []).slice(0,3)" :key="tag.tagId" class="tag-chip" :style="{ background: tag.color }">{{ tag.name }}</span>
              <span v-for="a in (task.assignees ?? []).slice(0,2)" :key="a.userId" class="assignee-avatar" :title="a.displayName">
                {{ (a.displayName || a.email).slice(0,1).toUpperCase() }}
              </span>
              <button
                v-if="subtaskCount(task.taskId)"
                class="subtask-toggle-btn"
                :class="{ open: expandedSubtasks.has(task.taskId) }"
                :title="expandedSubtasks.has(task.taskId) ? 'サブタスクを閉じる' : 'サブタスクを展開'"
                @click.stop="toggleSubtasks(task.taskId)"
              >
                <svg width="9" height="9" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><polyline points="9 11 12 14 22 4"/><path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/></svg>
                {{ subtasksDoneCount(task.taskId) }}/{{ subtaskCount(task.taskId) }}
                <svg class="expand-arrow" width="8" height="8" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
                  <polyline points="6 9 12 15 18 9"/>
                </svg>
              </button>
            </div>
          </div>
        </li>

        <!-- Inline subtasks (list view) -->
        <li v-if="expandedSubtasks.has(task.taskId)" class="subtask-inline-wrapper">
          <ul class="subtask-inline-list">
            <li
              v-for="sub in getSubtasks(task.taskId)"
              :key="sub.taskId"
              class="subtask-inline-item"
              role="button"
              tabindex="0"
              @click="router.push(`/workspaces/${wsId}/tasks/${sub.taskId}`)"
              @keydown.enter="router.push(`/workspaces/${wsId}/tasks/${sub.taskId}`)"
            >
              <svg class="subtask-indent-icon" width="10" height="10" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                <polyline points="9 18 15 12 9 6"/>
              </svg>
              <span class="status-chip sm" :style="STATUS_STYLES[sub.status]">{{ STATUS_LABELS[sub.status] }}</span>
              <span class="subtask-inline-title">{{ sub.title }}</span>
              <span v-if="sub.dueDate" class="subtask-due" :class="{ overdue: isOverdue(sub.dueDate) }">{{ formatDate(sub.dueDate) }}</span>
            </li>
          </ul>
        </li>
        </template>
      </ul>
      </template>

      <!-- ── Grouped view ── -->
      <div v-else-if="viewMode === 'grouped'">
        <div v-if="!orderedGroups.length" class="empty-state">
          <div class="empty-icon">
            <svg width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
              <polyline points="9 11 12 14 22 4"/>
              <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
            </svg>
          </div>
          <p class="empty-title">{{ hasActiveFilters ? '条件に一致するタスクがありません' : 'タスクがまだありません' }}</p>
          <button v-if="hasActiveFilters" class="btn-ghost" @click="clearFilters">フィルターをクリア</button>
          <button v-else class="btn-primary" @click="openCreate">最初のタスクを追加</button>
        </div>

        <div v-for="group in orderedGroups" :key="group.key" class="group-section">
          <!-- Group header -->
          <button class="group-header" @click="toggleGroup(group.key)" :aria-expanded="!collapsedGroups.has(group.key)">
            <svg class="group-chevron" :class="{ collapsed: collapsedGroups.has(group.key) }"
              width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
              <polyline points="6 9 12 15 18 9"/>
            </svg>
            <span class="group-name">{{ group.name }}</span>
            <span class="group-count">{{ group.tasks.length }}</span>
          </button>

          <!-- Group tasks -->
          <ul v-if="!collapsedGroups.has(group.key)" class="task-list grouped-list">
            <template v-for="task in group.tasks" :key="task.taskId">
              <li
                class="task-card"
                :class="{ selected: selectedIds.has(task.taskId), 'has-subtasks': subtaskCount(task.taskId) > 0, 'subtasks-open': expandedSubtasks.has(task.taskId) }"
                role="button"
                tabindex="0"
                @click="router.push(`/workspaces/${wsId}/tasks/${task.taskId}`)"
                @keydown.enter="router.push(`/workspaces/${wsId}/tasks/${task.taskId}`)"
              >
                <div class="card-check" @click.stop>
                  <input type="checkbox" :checked="selectedIds.has(task.taskId)" :aria-label="`${task.title} を選択`" @change="toggleSelect(task.taskId)" />
                </div>
                <div class="priority-stripe" :style="{ background: PRIORITY_COLORS[task.priority] }"></div>
                <div class="task-body">
                  <div class="task-top">
                    <span class="task-title">{{ task.title }}</span>
                    <div class="task-right">
                      <!-- Subtask toggle -->
                      <button
                        v-if="subtaskCount(task.taskId)"
                        class="subtask-toggle-btn"
                        :class="{ open: expandedSubtasks.has(task.taskId) }"
                        :title="expandedSubtasks.has(task.taskId) ? 'サブタスクを閉じる' : 'サブタスクを展開'"
                        @click.stop="toggleSubtasks(task.taskId)"
                      >
                        <svg width="9" height="9" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><polyline points="9 11 12 14 22 4"/><path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/></svg>
                        {{ subtasksDoneCount(task.taskId) }}/{{ subtaskCount(task.taskId) }}
                        <svg class="expand-arrow" width="8" height="8" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24">
                          <polyline points="6 9 12 15 18 9"/>
                        </svg>
                      </button>
                      <div class="status-wrap" @click.stop>
                        <span class="status-chip" :style="STATUS_STYLES[task.status]">{{ STATUS_LABELS[task.status] }}</span>
                        <select class="status-overlay" :value="task.status" @change="onStatusChange(task, ($event.target as HTMLSelectElement).value as TaskStatus)">
                          <option v-for="(label, val) in STATUS_LABELS" :key="val" :value="val">{{ label }}</option>
                        </select>
                      </div>
                      <div class="card-actions" @click.stop>
                        <button class="icon-btn" title="編集" @click="openEdit(task)">
                          <svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                            <path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/>
                            <path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/>
                          </svg>
                        </button>
                        <button class="icon-btn danger" title="削除" @click="onDelete(task)">
                          <svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                            <polyline points="3 6 5 6 21 6"/>
                            <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a1 1 0 011-1h4a1 1 0 011 1v2"/>
                          </svg>
                        </button>
                      </div>
                    </div>
                  </div>
                  <div class="task-meta">
                    <span v-if="task.dueDate" class="meta-tag" :class="{ overdue: isOverdue(task.dueDate) }">
                      <svg width="10" height="10" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                        <rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/>
                        <line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>
                      </svg>
                      {{ formatDate(task.dueDate) }}
                    </span>
                    <span v-if="task.priority !== 'none'" class="priority-tag" :style="{ color: PRIORITY_COLORS[task.priority] }">
                      <span class="priority-dot" :style="{ background: PRIORITY_COLORS[task.priority] }"></span>
                      {{ PRIORITY_LABELS[task.priority] }}
                    </span>
                    <span v-for="tag in (task.tags ?? []).slice(0,2)" :key="tag.tagId" class="tag-chip" :style="{ background: tag.color }">{{ tag.name }}</span>
                    <span v-for="a in (task.assignees ?? []).slice(0,2)" :key="a.userId" class="assignee-avatar" :title="a.displayName">
                      {{ (a.displayName || a.email).slice(0,1).toUpperCase() }}
                    </span>
                  </div>
                </div>
              </li>

              <!-- Inline subtasks -->
              <li v-if="expandedSubtasks.has(task.taskId)" class="subtask-inline-wrapper">
                <ul class="subtask-inline-list">
                  <li
                    v-for="sub in getSubtasks(task.taskId)"
                    :key="sub.taskId"
                    class="subtask-inline-item"
                    role="button"
                    tabindex="0"
                    @click="router.push(`/workspaces/${wsId}/tasks/${sub.taskId}`)"
                    @keydown.enter="router.push(`/workspaces/${wsId}/tasks/${sub.taskId}`)"
                  >
                    <svg class="subtask-indent-icon" width="10" height="10" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <polyline points="9 18 15 12 9 6"/>
                    </svg>
                    <span class="status-chip sm" :style="STATUS_STYLES[sub.status]">{{ STATUS_LABELS[sub.status] }}</span>
                    <span class="subtask-inline-title">{{ sub.title }}</span>
                  </li>
                </ul>
              </li>
            </template>
          </ul>
        </div>
      </div>

      <!-- ── Tree view ── -->
      <div v-else-if="viewMode === 'tree'" class="tree-view">
        <div v-if="!filteredTasks.length" class="empty-state">
          <div class="empty-icon">
            <svg width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
              <polyline points="9 11 12 14 22 4"/>
              <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
            </svg>
          </div>
          <p class="empty-title">{{ hasActiveFilters ? '条件に一致するタスクがありません' : 'タスクがまだありません' }}</p>
          <button v-if="hasActiveFilters" class="btn-ghost" @click="clearFilters">フィルターをクリア</button>
          <button v-else class="btn-primary" @click="openCreate">最初のタスクを追加</button>
        </div>

        <ul v-else class="tree-flat-list">
          <li
            v-for="{ task, depth } in flatTree"
            :key="task.taskId"
            class="tree-flat-row"
            :class="{ 'tree-flat-root': depth === 0, 'tree-flat-child': depth > 0 }"
            :style="{ '--tree-depth': depth }"
            role="button"
            tabindex="0"
            @click="router.push(`/workspaces/${wsId}/tasks/${task.taskId}`)"
            @keydown.enter="router.push(`/workspaces/${wsId}/tasks/${task.taskId}`)"
          >
            <!-- Indent + connector for depth > 0 -->
            <div v-if="depth > 0" class="tree-indent" :style="{ width: `${depth * 1.375}rem` }" aria-hidden="true">
              <span class="tree-elbow"></span>
            </div>

            <!-- Priority stripe (root only) -->
            <div v-if="depth === 0" class="tree-priority-stripe" :style="{ background: PRIORITY_COLORS[task.priority] }"></div>

            <div class="tree-row-content">
              <div class="tree-row-top">
                <span class="task-title">{{ task.title }}</span>
                <div class="tree-row-right">
                  <span v-if="task.dueDate" class="meta-tag" :class="{ overdue: isOverdue(task.dueDate) }">
                    <svg width="9" height="9" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/>
                      <line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>
                    </svg>
                    {{ formatDate(task.dueDate) }}
                  </span>
                  <div class="status-wrap" @click.stop>
                    <span class="status-chip" :class="depth > 0 ? 'sm' : ''" :style="STATUS_STYLES[task.status]">{{ STATUS_LABELS[task.status] }}</span>
                    <select class="status-overlay" :value="task.status" @change="onStatusChange(task, ($event.target as HTMLSelectElement).value as TaskStatus)">
                      <option v-for="(label, val) in STATUS_LABELS" :key="val" :value="val">{{ label }}</option>
                    </select>
                  </div>
                  <div class="card-actions" @click.stop>
                    <button class="icon-btn" title="編集" @click="openEdit(task)">
                      <svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                        <path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/>
                        <path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/>
                      </svg>
                    </button>
                    <button class="icon-btn danger" title="削除" @click="onDelete(task)">
                      <svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                        <polyline points="3 6 5 6 21 6"/>
                        <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a1 1 0 011-1h4a1 1 0 011 1v2"/>
                      </svg>
                    </button>
                  </div>
                </div>
              </div>
              <!-- Meta row (root only to keep subtasks compact) -->
              <div v-if="depth === 0" class="task-meta">
                <span v-if="categoryName(task.categoryId)" class="cat-tag">{{ categoryName(task.categoryId) }}</span>
                <span v-for="tag in (task.tags ?? []).slice(0,2)" :key="tag.tagId" class="tag-chip" :style="{ background: tag.color }">{{ tag.name }}</span>
                <span v-for="a in (task.assignees ?? []).slice(0,2)" :key="a.userId" class="assignee-avatar" :title="a.displayName">
                  {{ (a.displayName || a.email).slice(0,1).toUpperCase() }}
                </span>
              </div>
            </div>
          </li>
        </ul>
      </div>
    </template>
  </div>
</template>

<style scoped>
.page { max-width: 960px; }
.page.kanban-mode { max-width: none; }

/* ── Header ── */
.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 1rem;
  gap: 1rem;
}
.header-left { display: flex; align-items: center; gap: 0.75rem; min-width: 0; }
.header-right { display: flex; align-items: center; gap: 0.5rem; flex-shrink: 0; }

.page-title {
  font-size: 1.375rem;
  font-weight: 700;
  color: var(--color-heading);
  letter-spacing: -0.02em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.ws-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.7rem;
  font-weight: 500;
  color: var(--color-text-muted);
  padding: 0.2rem 0.5rem;
  background: var(--color-background-mute);
  border-radius: var(--radius-full);
  white-space: nowrap;
  flex-shrink: 0;
}
.ws-dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }
.ws-badge.connected { color: var(--success); background: var(--success-light); }

/* View toggle */
.view-toggle {
  display: flex;
  background: var(--color-background-mute);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  padding: 2px;
  gap: 2px;
}
.toggle-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  background: transparent;
  border: none;
  border-radius: calc(var(--radius-md) - 2px);
  color: var(--color-text-muted);
  cursor: pointer;
  transition: all 0.12s;
}
.toggle-btn:hover { color: var(--color-heading); }
.toggle-btn.active { background: var(--color-background-soft); color: var(--accent); box-shadow: var(--shadow-sm); }

/* ── Toolbar ── */
.toolbar {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 0.5rem;
}

.search-wrap {
  flex: 1;
  position: relative;
  display: flex;
  align-items: center;
  min-width: 0;
}
.search-icon { position: absolute; left: 0.625rem; color: var(--color-text-muted); pointer-events: none; flex-shrink: 0; }
.search-input {
  width: 100%;
  height: 34px;
  padding: 0 2rem 0 2rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-background-soft);
  color: var(--color-heading);
  font-size: 0.8375rem;
  font-family: inherit;
  transition: border-color 0.15s, box-shadow 0.15s;
}
.search-input::placeholder { color: var(--color-text-muted); }
.search-input:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px rgba(91,95,222,0.10); }
.search-clear {
  position: absolute;
  right: 0.5rem;
  width: 20px;
  height: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--color-background-mute);
  border: none;
  border-radius: var(--radius-sm);
  color: var(--color-text-muted);
  cursor: pointer;
  transition: all 0.1s;
}
.search-clear:hover { background: var(--color-border); color: var(--color-heading); }

.filter-toggle {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  height: 34px;
  padding: 0 0.75rem;
  background: var(--color-background-soft);
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md);
  font-size: 0.8rem;
  font-weight: 500;
  font-family: inherit;
  color: var(--color-text);
  cursor: pointer;
  transition: all 0.12s;
  white-space: nowrap;
  flex-shrink: 0;
}
.filter-toggle:hover { border-color: var(--accent-border, #c5c7f5); color: var(--accent); }
.filter-toggle.active { border-color: var(--accent); color: var(--accent); background: var(--accent-light); }
.filter-badge {
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  background: var(--accent);
  color: #fff;
  border-radius: var(--radius-full);
  font-size: 0.65rem;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.toolbar-right {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-shrink: 0;
}
.select-all-wrap { display: flex; align-items: center; }
.select-all-cb { accent-color: var(--accent); cursor: pointer; width: 14px; height: 14px; }
.results-count { font-size: 0.8125rem; white-space: nowrap; }
.count-num { font-weight: 600; color: var(--color-heading); }
.count-sep { color: var(--color-text-muted); font-weight: 400; }
.clear-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  font-size: 0.75rem;
  font-weight: 500;
  color: var(--color-text-muted);
  background: none;
  border: none;
  cursor: pointer;
  padding: 0.2rem 0.375rem;
  border-radius: var(--radius-sm);
  transition: all 0.1s;
  font-family: inherit;
}
.clear-btn:hover { background: var(--danger-light); color: var(--danger); }

.expand-all-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  background: none;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  cursor: pointer;
  color: var(--color-text-muted);
  transition: all 0.1s;
}
.expand-all-btn:hover { background: var(--color-background-mute); color: var(--color-text); }

/* ── Filter panel ── */
.filter-panel {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  padding: 0.625rem 0.875rem;
  background: var(--color-background-soft);
  border: 1.5px solid var(--accent-border, #c5c7f5);
  border-radius: var(--radius-lg);
  margin-bottom: 0.625rem;
}

.filter-select {
  height: 30px;
  padding: 0 0.5rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-background);
  color: var(--color-text);
  font-size: 0.775rem;
  font-family: inherit;
  cursor: pointer;
  transition: border-color 0.12s;
}
.filter-select:focus { outline: none; border-color: var(--accent); }

.my-tasks-toggle {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  font-size: 0.775rem;
  font-weight: 500;
  color: var(--color-text);
  cursor: pointer;
  white-space: nowrap;
}
.my-tasks-toggle input[type="checkbox"] { accent-color: var(--accent); }

.filter-slide-enter-active, .filter-slide-leave-active {
  transition: all 0.2s ease;
  overflow: hidden;
}
.filter-slide-enter-from, .filter-slide-leave-to {
  opacity: 0;
  max-height: 0;
  margin-bottom: 0;
  padding-top: 0;
  padding-bottom: 0;
}
.filter-slide-enter-to, .filter-slide-leave-from { opacity: 1; max-height: 100px; }

/* ── Bulk bar ── */
.bulk-bar {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 0.875rem;
  background: var(--accent-light);
  border: 1.5px solid var(--accent-border);
  border-radius: var(--radius-lg);
  margin-bottom: 0.625rem;
  flex-wrap: wrap;
}
.bulk-count { font-size: 0.8125rem; font-weight: 600; color: var(--accent); flex-shrink: 0; }
.bulk-select {
  height: 28px;
  padding: 0 0.5rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-background-soft);
  color: var(--color-text);
  font-size: 0.775rem;
  font-family: inherit;
}

.bulk-slide-enter-active, .bulk-slide-leave-active { transition: all 0.2s ease; overflow: hidden; }
.bulk-slide-enter-from, .bulk-slide-leave-to { opacity: 0; max-height: 0; margin-bottom: 0; padding-top: 0; padding-bottom: 0; }
.bulk-slide-enter-to, .bulk-slide-leave-from { opacity: 1; max-height: 80px; }

/* ── Skeleton ── */
.skeleton-list { display: flex; flex-direction: column; gap: 0.5rem; }
.skeleton-card {
  height: 64px;
  background: linear-gradient(90deg, #e8eaf0 25%, #f0f2f8 50%, #e8eaf0 75%);
  background-size: 200% 100%;
  animation: shimmer 1.4s infinite;
  border-radius: var(--radius-lg);
}
@keyframes shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }

/* ── Empty state ── */
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.625rem;
  padding: 4rem 2rem;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  text-align: center;
}
.empty-icon {
  width: 52px;
  height: 52px;
  background: var(--accent-light);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--accent);
  margin-bottom: 0.25rem;
}
.empty-title { font-size: 0.9375rem; font-weight: 600; color: var(--color-heading); }
.empty-desc { font-size: 0.8125rem; color: var(--color-text); margin-bottom: 0.375rem; }

/* ── Task list ── */
.task-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 0.375rem; }

.task-card {
  display: flex;
  align-items: stretch;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  cursor: pointer;
  transition: border-color 0.15s, box-shadow 0.15s, background 0.15s;
  overflow: hidden;
}
.task-card:hover {
  border-color: var(--accent-border, #c5c7f5);
  box-shadow: var(--shadow-md);
  background: var(--color-background);
}
.task-card.selected { border-color: var(--accent); background: var(--accent-light); }
.task-card:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

/* Checkbox: hidden until hover or bulk-active */
.card-check {
  display: flex;
  align-items: center;
  padding: 0 0.25rem 0 0.625rem;
  flex-shrink: 0;
  opacity: 0;
  transition: opacity 0.1s;
  width: 0;
  overflow: hidden;
}
.task-card:hover .card-check,
.task-card.selected .card-check,
.bulk-active .card-check {
  opacity: 1;
  width: auto;
  overflow: visible;
}
.card-check input[type="checkbox"] { accent-color: var(--accent); cursor: pointer; width: 14px; height: 14px; }

.priority-stripe { width: 3px; flex-shrink: 0; align-self: stretch; }

.task-body {
  flex: 1;
  min-width: 0;
  padding: 0.625rem 0.75rem;
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}

.task-top { display: flex; align-items: center; gap: 0.5rem; }
.task-title {
  flex: 1;
  min-width: 0;
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--color-heading);
  line-height: 1.4;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.task-right { display: flex; align-items: center; gap: 0.25rem; flex-shrink: 0; }

/* Status chip overlay */
.status-wrap { position: relative; flex-shrink: 0; }
.status-chip {
  display: inline-flex;
  align-items: center;
  font-size: 0.7rem;
  font-weight: 600;
  padding: 0.175rem 0.45rem;
  border-radius: var(--radius-full);
  white-space: nowrap;
  user-select: none;
  pointer-events: none;
}
.status-overlay { position: absolute; inset: 0; width: 100%; height: 100%; opacity: 0; cursor: pointer; font-size: 0; }

/* Action buttons: hidden until hover */
.card-actions {
  display: flex;
  align-items: center;
  gap: 1px;
  opacity: 0;
  transition: opacity 0.1s;
}
.task-card:hover .card-actions,
.task-card.selected .card-actions { opacity: 1; }

.icon-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  background: transparent;
  border: none;
  border-radius: var(--radius-sm);
  color: var(--color-text-muted);
  cursor: pointer;
  transition: all 0.1s;
  padding: 0;
}
.icon-btn:hover { background: var(--color-background-mute); color: var(--color-heading); }
.icon-btn.danger:hover { background: var(--danger-light); color: var(--danger); }

/* Meta */
.task-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 0.3rem; }
.meta-tag {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  font-size: 0.7rem;
  color: var(--color-text-muted);
}
.meta-tag.overdue { color: var(--danger); }
.overdue-badge {
  font-size: 0.6rem;
  font-weight: 700;
  padding: 0.05rem 0.3rem;
  background: var(--danger);
  color: #fff;
  border-radius: var(--radius-full);
}
.reminder-tag { color: var(--accent); }

.priority-tag { display: inline-flex; align-items: center; gap: 0.25rem; font-size: 0.7rem; font-weight: 600; }
.priority-dot { width: 5px; height: 5px; border-radius: 50%; flex-shrink: 0; }
.cat-tag { font-size: 0.675rem; font-weight: 500; padding: 0.1rem 0.375rem; background: #f5f3ff; color: #7c3aed; border-radius: var(--radius-sm); }
.tag-chip { font-size: 0.65rem; font-weight: 600; padding: 0.1rem 0.375rem; border-radius: var(--radius-full); color: #fff; }
.assignee-avatar {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--accent-light);
  color: var(--accent);
  font-size: 0.65rem;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1.5px solid var(--accent-border, #c5c7f5);
  flex-shrink: 0;
}

/* Subtask count badge (flat list) */
.subtask-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  font-size: 0.68rem;
  font-weight: 600;
  color: var(--color-text-muted);
  background: var(--color-background-mute);
  padding: 0.1rem 0.35rem;
  border-radius: var(--radius-full);
}

/* ── Grouped view ── */
.group-section { margin-bottom: 0.5rem; }

.group-header {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  width: 100%;
  padding: 0.5rem 0.625rem;
  background: none;
  border: none;
  border-radius: var(--radius-md);
  cursor: pointer;
  font-family: inherit;
  text-align: left;
  transition: background 0.1s;
}
.group-header:hover { background: var(--color-background-mute); }

.group-chevron {
  color: var(--color-text-muted);
  flex-shrink: 0;
  transition: transform 0.15s;
}
.group-chevron.collapsed { transform: rotate(-90deg); }

.group-name {
  font-size: 0.8125rem;
  font-weight: 700;
  color: var(--color-heading);
  flex: 1;
}
.group-count {
  font-size: 0.7rem;
  font-weight: 600;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  background: var(--color-background-mute);
  color: var(--color-text-muted);
  border-radius: var(--radius-full);
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.grouped-list { margin-left: 1rem; }

/* Subtask toggle button (grouped view) */
.subtask-toggle-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  height: 22px;
  padding: 0 0.4rem;
  background: var(--color-background-mute);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-full);
  font-size: 0.68rem;
  font-weight: 600;
  color: var(--color-text-muted);
  cursor: pointer;
  font-family: inherit;
  transition: all 0.1s;
  flex-shrink: 0;
}
.subtask-toggle-btn:hover { background: var(--accent-light); border-color: var(--accent-border); color: var(--accent); }
.subtask-toggle-btn.open { background: var(--accent-light); border-color: var(--accent-border); color: var(--accent); }
.expand-arrow { transition: transform 0.15s; }
.subtask-toggle-btn.open .expand-arrow { transform: rotate(180deg); }

/* Inline subtask list */
.subtask-inline-wrapper { list-style: none; }
.subtask-inline-list {
  list-style: none;
  padding: 0;
  margin: 0 0 0.25rem 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
}
.subtask-inline-item {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.35rem 0.625rem;
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: background 0.1s;
  border-left: 2px solid var(--color-border);
  margin-left: 0.5rem;
}
.subtask-inline-item:hover { background: var(--color-background-mute); border-left-color: var(--accent); }
.subtask-indent-icon { color: var(--color-border); flex-shrink: 0; }
.subtask-inline-title {
  font-size: 0.8125rem;
  color: var(--color-heading);
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.status-chip.sm {
  font-size: 0.625rem;
  padding: 0.1rem 0.35rem;
}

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
  border-radius: var(--radius-xl);
  width: 100%;
  max-width: 560px;
  max-height: 90vh;
  display: flex;
  flex-direction: column;
  box-shadow: var(--shadow-lg);
  overflow: hidden;
}
.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.25rem 1.5rem 0;
  flex-shrink: 0;
}
.modal-title { font-size: 1rem; font-weight: 700; color: var(--color-heading); }
.modal-header-actions { display: flex; align-items: center; gap: 0.5rem; }
.modal-close {
  width: 28px; height: 28px;
  display: flex; align-items: center; justify-content: center;
  background: none; border: none;
  color: var(--color-text); border-radius: var(--radius-md);
  cursor: pointer; transition: background 0.1s;
}
.modal-close:hover { background: var(--color-background-mute); }
.modal-body { padding: 1.25rem 1.5rem; overflow-y: auto; display: flex; flex-direction: column; gap: 0.875rem; flex: 1; }
.modal-footer { padding: 0.875rem 1.5rem; display: flex; justify-content: flex-end; gap: 0.5rem; border-top: 1px solid var(--color-border); flex-shrink: 0; }

/* Template dropdown */
.template-wrap { position: relative; }
.template-dropdown {
  position: absolute;
  top: calc(100% + 4px);
  right: 0;
  width: 240px;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-lg);
  z-index: 200;
  overflow: hidden;
}
.template-list { padding: 0.375rem 0; border-bottom: 1px solid var(--color-border); }
.template-item { display: flex; align-items: center; }
.template-name {
  flex: 1; padding: 0.4rem 0.875rem;
  background: none; border: none; text-align: left;
  font-size: 0.8125rem; color: var(--color-heading); cursor: pointer; font-family: inherit;
}
.template-name:hover { background: var(--color-background-mute); }
.template-del { padding: 0 0.625rem; background: none; border: none; color: var(--color-text-muted); cursor: pointer; font-size: 0.875rem; }
.template-del:hover { color: var(--danger); }
.template-empty { font-size: 0.8rem; color: var(--color-text-muted); padding: 0.625rem 0.875rem; }
.template-save { display: flex; gap: 0.375rem; padding: 0.5rem; }
.template-input {
  flex: 1; height: 28px; padding: 0 0.5rem;
  border: 1.5px solid var(--color-border); border-radius: var(--radius-md);
  background: var(--color-background); color: var(--color-heading);
  font-size: 0.775rem; font-family: inherit;
}
.template-input:focus { outline: none; border-color: var(--accent); }

/* Form fields */
.field { display: flex; flex-direction: column; gap: 0.3rem; }
.field label { font-size: 0.8rem; font-weight: 600; color: var(--color-heading); }
.field-hint { font-size: 0.7rem; font-weight: 400; color: var(--color-text-muted); }
.required { color: var(--danger); }
.field input, .field textarea, .field select {
  padding: 0.45rem 0.625rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-background);
  color: var(--color-heading);
  font-size: 0.875rem;
  font-family: inherit;
  transition: border-color 0.15s;
}
.field input:focus, .field textarea:focus, .field select:focus {
  outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px rgba(91,95,222,0.10);
}
.field textarea { resize: vertical; min-height: 72px; }
.field-row { display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; }

/* Chip selector */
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

/* Buttons */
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
  border-radius: var(--radius-md);
  font-size: 0.8375rem;
  font-weight: 600;
  cursor: pointer;
  transition: opacity 0.15s;
  box-shadow: 0 1px 4px rgba(91,95,222,0.25);
  white-space: nowrap;
  font-family: inherit;
}
.btn-primary:hover:not(:disabled) { opacity: 0.88; }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-primary.sm { height: 28px; font-size: 0.775rem; padding: 0 0.625rem; }

.btn-ghost {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  height: 36px;
  padding: 0 0.875rem;
  background: transparent;
  color: var(--color-text);
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md);
  font-size: 0.8375rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.12s;
  white-space: nowrap;
  font-family: inherit;
}
.btn-ghost:hover { background: var(--color-background-mute); }
.btn-ghost.sm { height: 28px; font-size: 0.775rem; padding: 0 0.625rem; }

.btn-danger-ghost {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  height: 36px;
  padding: 0 0.875rem;
  background: transparent;
  color: var(--danger);
  border: 1.5px solid rgba(239,68,68,0.3);
  border-radius: var(--radius-md);
  font-size: 0.8375rem;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.12s;
  white-space: nowrap;
  font-family: inherit;
}
.btn-danger-ghost:hover { background: var(--danger-light); border-color: var(--danger); }
.btn-danger-ghost.sm { height: 28px; font-size: 0.775rem; padding: 0 0.625rem; }

.error-msg { color: var(--danger); font-size: 0.8125rem; }

@media (max-width: 640px) {
  .field-row { grid-template-columns: 1fr; }
  .toolbar { flex-wrap: wrap; }
  .toolbar-right { order: -1; width: 100%; justify-content: flex-end; }
}

/* ── Tree view ── */
.tree-view { display: flex; flex-direction: column; gap: 0; }
.tree-flat-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 0.3rem; }

.tree-flat-row {
  display: flex;
  align-items: stretch;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: var(--color-background-soft);
  cursor: pointer;
  transition: box-shadow 0.12s, background 0.12s;
  overflow: hidden;
  min-height: 44px;
}
.tree-flat-row:hover { box-shadow: var(--shadow-sm); background: var(--color-background-mute); }
.tree-flat-root { min-height: 52px; }
.tree-flat-child {
  border-color: var(--color-border);
  background: var(--color-background);
  border-radius: var(--radius-md);
  min-height: 38px;
}
.tree-flat-child:hover { background: var(--color-background-soft); }

/* Indent block that shows the └ connector */
.tree-indent {
  flex-shrink: 0;
  position: relative;
  display: flex;
  align-items: center;
  justify-content: flex-end;
}
.tree-elbow {
  display: block;
  position: absolute;
  right: 0;
  top: 0;
  bottom: 50%;
  width: 10px;
  border-left: 1.5px solid var(--color-border);
  border-bottom: 1.5px solid var(--color-border);
  border-bottom-left-radius: 4px;
}

.tree-priority-stripe {
  width: 3px;
  flex-shrink: 0;
  background: var(--color-border);
}

.tree-row-content {
  flex: 1;
  padding: 0.55rem 0.85rem;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}
.tree-flat-child .tree-row-content { padding: 0.4rem 0.75rem; }

.tree-row-top {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  min-width: 0;
}
.tree-row-top .task-title { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.tree-row-right {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  flex-shrink: 0;
}
</style>
