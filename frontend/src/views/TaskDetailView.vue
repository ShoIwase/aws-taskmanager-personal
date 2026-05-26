<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { tasks as tasksApi, comments as commentsApi } from '@/api/client'
import { useTaskStore } from '@/stores/task'
import { useWorkspaceStore } from '@/stores/workspace'
import type { Task, Comment, TaskStatus, TaskPriority } from '@/api/types'

const route  = useRoute()
const router = useRouter()
const wsId   = route.params.wsId as string
const taskId = route.params.taskId as string

const taskStore = useTaskStore()
const wsStore   = useWorkspaceStore()

const task     = ref<Task | null>(null)
const comments = ref<Comment[]>([])
const loading  = ref(true)
const error    = ref('')

// ── Edit task ─────────────────────────────────────────────────────────────────
const editing  = ref(false)
const editForm = ref({ title: '', description: '', status: 'todo' as TaskStatus, priority: 'medium' as TaskPriority, dueDate: '', reminderAt: '', categoryId: '' })
const editError = ref('')
const saving   = ref(false)

// ── Comments ──────────────────────────────────────────────────────────────────
const newComment    = ref('')
const commentError  = ref('')
const submittingCmt = ref(false)
const editingCmt    = ref<string | null>(null)
const editCmtContent = ref('')

// ── Subtask create ────────────────────────────────────────────────────────────
const newSubtaskTitle = ref('')
const addingSubtask   = ref(false)

onMounted(async () => {
  try {
    await Promise.allSettled([
      wsStore.fetchMembers(wsId),
      wsStore.fetchCategories(wsId),
      wsStore.fetchTags(wsId),
    ])
    task.value     = await tasksApi.get(wsId, taskId)
    const resp     = await commentsApi.list(wsId, taskId)
    comments.value = resp.comments
  } catch {
    error.value = 'タスクが見つかりませんでした（削除済みの可能性があります）'
  } finally {
    loading.value = false
  }
})

function openEdit() {
  if (!task.value) return
  editForm.value = {
    title:       task.value.title,
    description: task.value.description ?? '',
    status:      task.value.status,
    priority:    task.value.priority,
    dueDate:     task.value.dueDate   ? toLocalDateTimeStr(task.value.dueDate,   true)  : '',
    reminderAt:  task.value.reminderAt ? toLocalDateTimeStr(task.value.reminderAt, false) : '',
    categoryId:  task.value.categoryId ?? '',
  }
  editError.value = ''
  editing.value   = true
}

async function saveEdit() {
  if (!editForm.value.title.trim()) { editError.value = 'タイトルは必須です'; return }
  if (editForm.value.status === 'done' && hasIncompleteSubtasks()) {
    editError.value = '未完了のサブタスクがあります。すべて完了またはキャンセルにしてください。'
    return
  }
  saving.value    = true
  editError.value = ''
  try {
    const updated = await taskStore.update(wsId, taskId, {
      title:       editForm.value.title.trim(),
      description: editForm.value.description.trim() || undefined,
      status:      editForm.value.status,
      priority:    editForm.value.priority,
      categoryId:  editForm.value.categoryId || undefined,
      dueDate:     editForm.value.dueDate
        ? Math.floor(new Date(editForm.value.dueDate).getTime() / 1000)
        : null,
      reminderAt:  editForm.value.reminderAt
        ? Math.floor(new Date(editForm.value.reminderAt).getTime() / 1000)
        : null,
    })
    task.value  = updated
    editing.value = false
  } catch (e: unknown) {
    editError.value = e instanceof Error ? e.message : '保存に失敗しました'
  } finally {
    saving.value = false
  }
}

async function deleteTask() {
  if (!confirm(`「${task.value?.title}」を削除しますか？`)) return
  await taskStore.remove(wsId, taskId)
  router.push(`/workspaces/${wsId}`)
}

// ── Inline status change ──────────────────────────────────────────────────────
const statusError = ref('')
let statusErrorTimer = 0

function showStatusError(msg: string) {
  statusError.value = msg
  clearTimeout(statusErrorTimer)
  statusErrorTimer = window.setTimeout(() => { statusError.value = '' }, 4000)
}

function hasIncompleteSubtasks() {
  return (task.value?.subtasks ?? []).some(s => s.status !== 'done' && s.status !== 'cancelled')
}

async function updateStatus(status: TaskStatus) {
  if (!task.value || task.value.status === status) return
  if (status === 'done' && hasIncompleteSubtasks()) {
    showStatusError('未完了のサブタスクがあります。すべて完了またはキャンセルにしてください。')
    return
  }
  try {
    task.value = await taskStore.update(wsId, taskId, { status })
  } catch { /* silent */ }
}

// ── Comments ──────────────────────────────────────────────────────────────────
async function postComment() {
  if (!newComment.value.trim()) return
  submittingCmt.value = true
  commentError.value  = ''
  try {
    const c = await commentsApi.create(wsId, taskId, { content: newComment.value.trim() })
    comments.value = [...comments.value, c]
    newComment.value = ''
  } catch (e: unknown) {
    commentError.value = e instanceof Error ? e.message : '投稿に失敗しました'
  } finally {
    submittingCmt.value = false
  }
}

function startEditComment(c: Comment) {
  editingCmt.value    = c.commentId
  editCmtContent.value = c.content
}

async function saveComment(c: Comment) {
  if (!editCmtContent.value.trim()) return
  try {
    const updated = await commentsApi.update(wsId, taskId, c.commentId, { content: editCmtContent.value.trim() })
    comments.value = comments.value.map(x => x.commentId === c.commentId ? updated : x)
    editingCmt.value = null
  } catch (e: unknown) {
    commentError.value = e instanceof Error ? e.message : '保存に失敗しました'
  }
}

async function deleteComment(c: Comment) {
  if (!confirm('コメントを削除しますか？')) return
  await commentsApi.delete(wsId, taskId, c.commentId)
  comments.value = comments.value.filter(x => x.commentId !== c.commentId)
}

// ── Subtask ───────────────────────────────────────────────────────────────────
async function addSubtask() {
  if (addingSubtask.value || !newSubtaskTitle.value.trim()) return
  addingSubtask.value = true
  try {
    await taskStore.create(wsId, { title: newSubtaskTitle.value.trim(), parentId: taskId })
    task.value = await tasksApi.get(wsId, taskId)
    newSubtaskTitle.value = ''
  } finally {
    addingSubtask.value = false
  }
}

// ── UI helpers ────────────────────────────────────────────────────────────────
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
  none: 'なし', low: '低', medium: '中', high: '高', urgent: '緊急',
}

const PRIORITY_COLORS: Record<TaskPriority, string> = {
  none: '#94a3b8', low: '#22c55e', medium: '#f59e0b', high: '#ef4444', urgent: '#b91c1c',
}

function formatDate(ts: number | undefined) {
  if (!ts) return ''
  return new Date(ts * 1000).toLocaleDateString('ja-JP', { year: 'numeric', month: 'short', day: 'numeric' })
}
function formatDateTime(ts: number) {
  return new Date(ts * 1000).toLocaleString('ja-JP', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

function toLocalDateTimeStr(ts: number, dateOnly = false): string {
  const d = new Date(ts * 1000)
  const p = (n: number) => String(n).padStart(2, '0')
  const base = `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
  return dateOnly ? base : `${base}T${p(d.getHours())}:${p(d.getMinutes())}`
}

const categoryName = computed(() => {
  if (!task.value?.categoryId) return null
  return wsStore.catList.find(c => c.categoryId === task.value!.categoryId)?.name ?? null
})

const subtasksDone = computed(() =>
  (task.value?.subtasks ?? []).filter(s => s.status === 'done').length
)

function memberName(userId: string): string {
  return wsStore.memberList.find(m => m.userId === userId)?.displayName ?? userId
}
</script>

<template>
  <div class="page">
    <!-- Back button -->
    <button class="back-btn" @click="router.push(`/workspaces/${wsId}`)">
      <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
        <polyline points="15 18 9 12 15 6"/>
      </svg>
      タスク一覧に戻る
    </button>

    <!-- Loading -->
    <div v-if="loading" class="skeleton-detail">
      <div class="skeleton-title"></div>
      <div class="skeleton-body"></div>
    </div>

    <!-- Error -->
    <div v-else-if="error" class="error-state">
      <p>{{ error }}</p>
      <button class="btn-ghost" @click="router.back()">戻る</button>
    </div>

    <template v-else-if="task">
      <!-- Edit modal -->
      <div v-if="editing" class="modal-backdrop" @click.self="editing = false">
        <div class="modal" role="dialog" aria-modal="true" aria-labelledby="edit-modal-title">
          <div class="modal-header">
            <h2 id="edit-modal-title" class="modal-title">タスクを編集</h2>
            <button class="modal-close" @click="editing = false" aria-label="閉じる">
              <svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
              </svg>
            </button>
          </div>
          <div class="modal-body">
            <div class="field">
              <label>タイトル <span class="required">*</span></label>
              <input v-model="editForm.title" type="text" maxlength="200" />
            </div>
            <div class="field">
              <label>説明</label>
              <textarea v-model="editForm.description" rows="4" maxlength="10000" />
            </div>
            <div class="field-row">
              <div class="field">
                <label>ステータス</label>
                <select v-model="editForm.status">
                  <option value="todo">未着手</option>
                  <option value="in_progress">進行中</option>
                  <option value="in_review">レビュー中</option>
                  <option value="done">完了</option>
                  <option value="cancelled">キャンセル</option>
                </select>
              </div>
              <div class="field">
                <label>優先度</label>
                <select v-model="editForm.priority">
                  <option value="none">なし</option>
                  <option value="low">低</option>
                  <option value="medium">中</option>
                  <option value="high">高</option>
                  <option value="urgent">緊急</option>
                </select>
              </div>
              <div class="field">
                <label>期限</label>
                <input v-model="editForm.dueDate" type="date" />
              </div>
            </div>
            <div class="field">
              <label>リマインダー</label>
              <input v-model="editForm.reminderAt" type="datetime-local" step="300" />
            </div>
            <div v-if="wsStore.catList.length" class="field">
              <label>カテゴリ</label>
              <select v-model="editForm.categoryId">
                <option value="">なし</option>
                <option v-for="c in wsStore.catList" :key="c.categoryId" :value="c.categoryId">{{ c.name }}</option>
              </select>
            </div>
            <p v-if="editError" class="error-msg" role="alert">{{ editError }}</p>
          </div>
          <div class="modal-footer">
            <button class="btn-ghost" @click="editing = false">キャンセル</button>
            <button class="btn-primary" :disabled="saving" @click="saveEdit">
              {{ saving ? '保存中…' : '保存' }}
            </button>
          </div>
        </div>
      </div>

      <!-- Two-column layout -->
      <div class="detail-layout">

        <!-- ── Main content ── -->
        <div class="detail-main">
          <!-- Title block -->
          <div class="title-block">
            <h1 class="task-title">{{ task.title }}</h1>
            <div class="title-actions">
              <button class="btn-ghost sm" @click="openEdit">
                <svg width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                  <path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/>
                  <path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/>
                </svg>
                編集
              </button>
              <button class="btn-danger-ghost sm" @click="deleteTask">
                <svg width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                  <polyline points="3 6 5 6 21 6"/>
                  <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a1 1 0 011-1h4a1 1 0 011 1v2"/>
                </svg>
                削除
              </button>
            </div>
          </div>

          <!-- Description -->
          <div v-if="task.description" class="desc-block">
            <p class="desc-text">{{ task.description }}</p>
          </div>

          <!-- Subtasks (サブタスクにはサブタスクを登録不可) -->
          <section v-if="!task.parentId" class="section">
            <div class="section-header">
              <h2 class="section-title">サブタスク</h2>
              <span v-if="task.subtasks?.length" class="section-badge">
                {{ subtasksDone }} / {{ task.subtasks.length }}
              </span>
            </div>

            <!-- Progress bar -->
            <div v-if="task.subtasks?.length" class="subtask-progress">
              <div
                class="subtask-progress-bar"
                :style="{ width: `${Math.round(subtasksDone / task.subtasks.length * 100)}%` }"
              ></div>
            </div>

            <ul v-if="task.subtasks?.length" class="subtask-list">
              <li v-for="sub in task.subtasks" :key="sub.taskId" class="subtask-item">
                <span
                  class="subtask-status"
                  :style="STATUS_STYLES[sub.status]"
                >{{ STATUS_LABELS[sub.status] }}</span>
                <button
                  class="subtask-title"
                  @click="router.push(`/workspaces/${wsId}/tasks/${sub.taskId}`)"
                >{{ sub.title }}</button>
              </li>
            </ul>

            <div class="add-subtask">
              <input
                v-model="newSubtaskTitle"
                type="text"
                placeholder="サブタスクを追加…"
                maxlength="200"
                class="subtask-input"
                @keyup.enter="!$event.isComposing && addSubtask()"
              />
              <button class="btn-primary sm" :disabled="addingSubtask || !newSubtaskTitle.trim()" @click="addSubtask">追加</button>
            </div>
          </section>

          <!-- Comments -->
          <section class="section">
            <div class="section-header">
              <h2 class="section-title">コメント</h2>
              <span v-if="comments.length" class="section-badge">{{ comments.length }}</span>
            </div>

            <ul v-if="comments.length" class="comment-list">
              <li v-for="c in comments" :key="c.commentId" class="comment-item">
                <div class="comment-header">
                  <div class="comment-avatar">{{ memberName(c.createdBy).slice(0,1).toUpperCase() }}</div>
                  <div class="comment-meta">
                    <span class="comment-author">{{ memberName(c.createdBy) }}</span>
                    <span class="comment-date">{{ formatDateTime(c.createdAt) }}</span>
                  </div>
                  <div class="comment-actions">
                    <button class="icon-btn" @click="startEditComment(c)" title="編集">
                      <svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                        <path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/>
                        <path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/>
                      </svg>
                    </button>
                    <button class="icon-btn danger" @click="deleteComment(c)" title="削除">
                      <svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                        <polyline points="3 6 5 6 21 6"/>
                        <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a1 1 0 011-1h4a1 1 0 011 1v2"/>
                      </svg>
                    </button>
                  </div>
                </div>
                <template v-if="editingCmt === c.commentId">
                  <textarea v-model="editCmtContent" rows="3" class="comment-input" maxlength="5000" />
                  <div class="comment-edit-actions">
                    <button class="btn-ghost sm" @click="editingCmt = null">キャンセル</button>
                    <button class="btn-primary sm" @click="saveComment(c)">保存</button>
                  </div>
                </template>
                <p v-else class="comment-body">{{ c.content }}</p>
              </li>
            </ul>

            <!-- New comment -->
            <div class="new-comment">
              <textarea
                v-model="newComment"
                rows="3"
                class="comment-input"
                placeholder="コメントを追加…"
                maxlength="5000"
              />
              <p v-if="commentError" class="error-msg" role="alert">{{ commentError }}</p>
              <div class="new-comment-actions">
                <button
                  class="btn-primary sm"
                  :disabled="submittingCmt || !newComment.trim()"
                  @click="postComment"
                >
                  {{ submittingCmt ? '投稿中…' : 'コメントを投稿' }}
                </button>
              </div>
            </div>
          </section>
        </div>

        <!-- ── Sidebar ── -->
        <aside class="detail-sidebar">
          <div class="sidebar-card">
            <!-- Status -->
            <div class="sidebar-row">
              <span class="sidebar-label">ステータス</span>
              <div class="status-pills">
                <button
                  v-for="(label, val) in STATUS_LABELS"
                  :key="val"
                  class="status-pill"
                  :class="{ active: task.status === val }"
                  :style="task.status === val ? STATUS_STYLES[val] : {}"
                  @click="updateStatus(val as TaskStatus)"
                >{{ label }}</button>
              </div>
            </div>
            <p v-if="statusError" class="status-error">{{ statusError }}</p>

            <div class="sidebar-divider"></div>

            <!-- Priority -->
            <div class="sidebar-row">
              <span class="sidebar-label">優先度</span>
              <span class="priority-badge" :style="{ color: PRIORITY_COLORS[task.priority] }">
                <span class="priority-dot" :style="{ background: PRIORITY_COLORS[task.priority] }"></span>
                {{ PRIORITY_LABELS[task.priority] }}
              </span>
            </div>

            <!-- Due date -->
            <div v-if="task.dueDate" class="sidebar-row">
              <span class="sidebar-label">期限</span>
              <span class="sidebar-value">{{ formatDate(task.dueDate) }}</span>
            </div>

            <!-- Reminder -->
            <div v-if="task.reminderAt" class="sidebar-row">
              <span class="sidebar-label">リマインダー</span>
              <span class="sidebar-value">{{ formatDateTime(task.reminderAt) }}</span>
            </div>

            <!-- Category -->
            <div v-if="categoryName" class="sidebar-row">
              <span class="sidebar-label">カテゴリ</span>
              <span class="cat-chip">{{ categoryName }}</span>
            </div>

            <!-- Tags -->
            <div v-if="task.tags?.length" class="sidebar-row">
              <span class="sidebar-label">タグ</span>
              <div class="tag-list">
                <span
                  v-for="tag in task.tags"
                  :key="tag.tagId"
                  class="tag-chip"
                  :style="{ background: tag.color }"
                >{{ tag.name }}</span>
              </div>
            </div>

            <!-- Assignees -->
            <div v-if="task.assignees?.length" class="sidebar-row">
              <span class="sidebar-label">担当者</span>
              <div class="assignee-list">
                <div v-for="a in task.assignees" :key="a.userId" class="assignee-item">
                  <div class="assignee-avatar">{{ a.displayName.slice(0,1).toUpperCase() }}</div>
                  <span class="assignee-name">{{ a.displayName }}</span>
                </div>
              </div>
            </div>

            <div class="sidebar-divider"></div>

            <!-- Dates -->
            <div class="sidebar-row">
              <span class="sidebar-label">作成日</span>
              <span class="sidebar-value muted">{{ formatDate(task.createdAt) }}</span>
            </div>
            <div v-if="task.updatedAt && task.updatedAt !== task.createdAt" class="sidebar-row">
              <span class="sidebar-label">更新日</span>
              <span class="sidebar-value muted">{{ formatDate(task.updatedAt) }}</span>
            </div>
          </div>
        </aside>
      </div>
    </template>
  </div>
</template>

<style scoped>
.page { max-width: 1000px; }

/* ── Back button ── */
.back-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  background: none;
  border: none;
  color: var(--color-text);
  font-size: 0.8125rem;
  font-weight: 500;
  cursor: pointer;
  padding: 0;
  margin-bottom: 1.25rem;
  transition: color 0.12s;
}
.back-btn:hover { color: var(--accent); }

/* ── Skeleton ── */
.skeleton-detail { display: flex; flex-direction: column; gap: 1rem; }
.skeleton-title {
  height: 36px; width: 60%;
  background: linear-gradient(90deg, #e8eaf0 25%, #f0f2f8 50%, #e8eaf0 75%);
  background-size: 200% 100%;
  animation: shimmer 1.4s infinite;
  border-radius: var(--radius-md);
}
.skeleton-body {
  height: 200px;
  background: linear-gradient(90deg, #e8eaf0 25%, #f0f2f8 50%, #e8eaf0 75%);
  background-size: 200% 100%;
  animation: shimmer 1.4s infinite;
  border-radius: var(--radius-lg);
}
@keyframes shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }

/* ── Error state ── */
.error-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.75rem;
  padding: 3rem;
  color: var(--danger);
  text-align: center;
}

/* ── Two-column layout ── */
.detail-layout {
  display: flex;
  gap: 1.5rem;
  align-items: flex-start;
}
.detail-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.detail-sidebar {
  width: 256px;
  flex-shrink: 0;
}

/* ── Title block ── */
.title-block {
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
  padding: 1.25rem;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
}
.task-title {
  flex: 1;
  font-size: 1.25rem;
  font-weight: 700;
  color: var(--color-heading);
  line-height: 1.35;
  letter-spacing: -0.02em;
  margin: 0;
}
.title-actions {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  flex-shrink: 0;
}

/* ── Description ── */
.desc-block {
  padding: 1rem 1.25rem;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
}
.desc-text {
  font-size: 0.875rem;
  color: var(--color-text);
  white-space: pre-wrap;
  line-height: 1.65;
  margin: 0;
}

/* ── Sections ── */
.section {
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  padding: 1.125rem 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.section-header {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}
.section-title {
  font-size: 0.9rem;
  font-weight: 700;
  color: var(--color-heading);
  margin: 0;
}
.section-badge {
  font-size: 0.7rem;
  font-weight: 600;
  padding: 0.1rem 0.45rem;
  background: var(--color-background-mute);
  color: var(--color-text);
  border-radius: var(--radius-full);
}

/* ── Subtasks ── */
.subtask-progress {
  height: 4px;
  background: var(--color-background-mute);
  border-radius: var(--radius-full);
  overflow: hidden;
}
.subtask-progress-bar {
  height: 100%;
  background: var(--success);
  border-radius: var(--radius-full);
  transition: width 0.3s ease;
}

.subtask-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 0.375rem; }
.subtask-item {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.375rem 0;
}
.subtask-status {
  font-size: 0.675rem;
  font-weight: 600;
  padding: 0.15rem 0.4rem;
  border-radius: var(--radius-sm);
  white-space: nowrap;
  flex-shrink: 0;
}
.subtask-title {
  font-size: 0.875rem;
  color: var(--accent);
  background: none;
  border: none;
  cursor: pointer;
  padding: 0;
  text-align: left;
  font-family: inherit;
  line-height: 1.4;
}
.subtask-title:hover { text-decoration: underline; }

.add-subtask {
  display: flex;
  gap: 0.5rem;
  align-items: center;
}
.subtask-input {
  flex: 1;
  height: 34px;
  padding: 0 0.625rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-background);
  color: var(--color-heading);
  font-size: 0.875rem;
  font-family: inherit;
  transition: border-color 0.15s;
}
.subtask-input:focus { outline: none; border-color: var(--accent); }
.subtask-input::placeholder { color: var(--color-text-muted); }

/* ── Comments ── */
.comment-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 0.875rem; }
.comment-item {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.comment-header {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}
.comment-avatar {
  width: 28px;
  height: 28px;
  background: var(--accent-light);
  color: var(--accent);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.75rem;
  font-weight: 700;
  flex-shrink: 0;
}
.comment-meta { flex: 1; display: flex; flex-direction: column; gap: 0.05rem; }
.comment-author { font-size: 0.8125rem; font-weight: 600; color: var(--color-heading); }
.comment-date   { font-size: 0.7rem; color: var(--color-text-muted); }
.comment-actions { display: flex; gap: 2px; }
.comment-body {
  font-size: 0.875rem;
  color: var(--color-text);
  white-space: pre-wrap;
  margin: 0;
  padding-left: 2.25rem;
  line-height: 1.6;
}
.comment-edit-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.375rem;
}
.comment-input {
  width: 100%;
  padding: 0.5rem 0.625rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-background);
  color: var(--color-heading);
  font-size: 0.875rem;
  font-family: inherit;
  resize: vertical;
  min-height: 80px;
  transition: border-color 0.15s;
  box-sizing: border-box;
}
.comment-input:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px rgba(91,95,222,0.10); }
.comment-input::placeholder { color: var(--color-text-muted); }

.new-comment { display: flex; flex-direction: column; gap: 0.5rem; }
.new-comment-actions { display: flex; justify-content: flex-end; }

/* ── Sidebar card ── */
.sidebar-card {
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  padding: 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.sidebar-row {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}
.sidebar-label {
  font-size: 0.7rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--color-text-muted);
}
.sidebar-value {
  font-size: 0.8375rem;
  color: var(--color-heading);
  font-weight: 500;
}
.sidebar-value.muted { color: var(--color-text); font-weight: 400; }
.sidebar-divider {
  height: 1px;
  background: var(--color-border);
  margin: 0.125rem 0;
}

/* Status pills */
.status-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem;
}
.status-pill {
  font-size: 0.7rem;
  font-weight: 600;
  padding: 0.25rem 0.5rem;
  border-radius: var(--radius-full);
  background: var(--color-background-mute);
  color: var(--color-text);
  border: 1.5px solid transparent;
  cursor: pointer;
  transition: all 0.12s;
}
.status-pill:hover:not(.active) {
  border-color: var(--color-border-hover);
  color: var(--color-heading);
}
.status-pill.active { border-color: transparent; }
.status-error { font-size: 0.75rem; color: var(--danger, #dc2626); margin: 0.25rem 0 0; }

/* Priority */
.priority-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  font-size: 0.8375rem;
  font-weight: 600;
}
.priority-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

/* Category */
.cat-chip {
  display: inline-flex;
  font-size: 0.775rem;
  font-weight: 500;
  padding: 0.2rem 0.5rem;
  background: #f5f3ff;
  color: #7c3aed;
  border-radius: var(--radius-sm);
}

/* Tags */
.tag-list { display: flex; flex-wrap: wrap; gap: 0.3rem; }
.tag-chip {
  font-size: 0.7rem;
  font-weight: 600;
  padding: 0.2rem 0.5rem;
  border-radius: var(--radius-full);
  color: #fff;
}

/* Assignees */
.assignee-list { display: flex; flex-direction: column; gap: 0.375rem; }
.assignee-item {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}
.assignee-avatar {
  width: 24px;
  height: 24px;
  background: var(--color-background-mute);
  border: 1px solid var(--color-border);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.65rem;
  font-weight: 700;
  color: var(--color-text);
  flex-shrink: 0;
}
.assignee-name { font-size: 0.8125rem; color: var(--color-heading); }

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
  max-width: 540px;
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
.modal-title {
  font-size: 1rem;
  font-weight: 700;
  color: var(--color-heading);
}
.modal-close {
  width: 28px; height: 28px;
  display: flex; align-items: center; justify-content: center;
  background: none; border: none;
  color: var(--color-text); border-radius: var(--radius-md);
  cursor: pointer;
}
.modal-close:hover { background: var(--color-background-mute); }
.modal-body {
  padding: 1.25rem 1.5rem;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 0.875rem;
  flex: 1;
}
.modal-footer {
  padding: 0.875rem 1.5rem;
  display: flex;
  justify-content: flex-end;
  gap: 0.5rem;
  border-top: 1px solid var(--color-border);
}

/* ── Form fields ── */
.field { display: flex; flex-direction: column; gap: 0.3rem; }
.field label { font-size: 0.8rem; font-weight: 600; color: var(--color-heading); }
.required { color: var(--danger); }
.field input, .field textarea, .field select {
  padding: 0.45rem 0.625rem;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md);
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
.field textarea { resize: vertical; min-height: 80px; }
.field-row { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 0.75rem; }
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
  border-radius: var(--radius-md);
  font-size: 0.8375rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s;
  box-shadow: 0 1px 4px rgba(91,95,222,0.25);
  white-space: nowrap;
}
.btn-primary:hover:not(:disabled) { background: var(--accent-hover); }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-primary.sm { height: 30px; font-size: 0.775rem; padding: 0 0.625rem; }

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
}
.btn-ghost:hover { background: var(--color-background-mute); border-color: var(--color-border-hover); color: var(--color-heading); }
.btn-ghost.sm { height: 30px; font-size: 0.775rem; padding: 0 0.625rem; }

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
}
.btn-danger-ghost:hover { background: var(--danger-light); border-color: var(--danger); }
.btn-danger-ghost.sm { height: 30px; font-size: 0.775rem; padding: 0 0.625rem; }

.icon-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  background: transparent;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  color: var(--color-text-muted);
  cursor: pointer;
  transition: all 0.12s;
  padding: 0;
}
.icon-btn:hover { background: var(--color-background-mute); border-color: var(--color-border); color: var(--color-heading); }
.icon-btn.danger:hover { background: var(--danger-light); border-color: rgba(239,68,68,0.3); color: var(--danger); }

/* ── Responsive ── */
@media (max-width: 767px) {
  .detail-layout { flex-direction: column-reverse; }
  .detail-sidebar { width: 100%; }
  .status-pills { flex-wrap: wrap; }
  .field-row { grid-template-columns: 1fr 1fr; }
  .field-row .field:last-child { grid-column: 1 / -1; }
}
</style>
