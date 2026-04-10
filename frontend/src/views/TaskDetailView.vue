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
const editForm = ref({ title: '', description: '', status: 'todo' as TaskStatus, priority: 'medium' as TaskPriority, dueDate: '' })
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
  await wsStore.fetchMembers(wsId)
  await wsStore.fetchCategories(wsId)
  await wsStore.fetchTags(wsId)
  try {
    task.value     = await tasksApi.get(wsId, taskId)
    const resp     = await commentsApi.list(wsId, taskId)
    comments.value = resp.comments
  } catch {
    error.value = 'タスクの読み込みに失敗しました'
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
    dueDate:     task.value.dueDate
      ? new Date(task.value.dueDate * 1000).toISOString().slice(0, 10)
      : '',
  }
  editError.value = ''
  editing.value   = true
}

async function saveEdit() {
  if (!editForm.value.title.trim()) { editError.value = 'タイトルは必須です'; return }
  saving.value    = true
  editError.value = ''
  try {
    const updated = await taskStore.update(wsId, taskId, {
      title:       editForm.value.title.trim(),
      description: editForm.value.description.trim() || undefined,
      status:      editForm.value.status,
      priority:    editForm.value.priority,
      dueDate:     editForm.value.dueDate
        ? Math.floor(new Date(editForm.value.dueDate).getTime() / 1000)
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
  if (!newSubtaskTitle.value.trim()) return
  addingSubtask.value = true
  try {
    await taskStore.create(wsId, { title: newSubtaskTitle.value.trim(), parentId: taskId })
    // Reload full task to get updated subtasks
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
const PRIORITY_COLORS: Record<TaskPriority, string> = {
  none: '#9e9e9e', low: '#8bc34a', medium: '#ffa726', high: '#ef5350', urgent: '#b71c1c',
}
function formatDate(ts: number | undefined) {
  if (!ts) return ''
  return new Date(ts * 1000).toLocaleDateString('ja-JP')
}
function formatDateTime(ts: number) {
  return new Date(ts * 1000).toLocaleString('ja-JP')
}

const categoryName = computed(() => {
  if (!task.value?.categoryId) return null
  return wsStore.catList.find(c => c.categoryId === task.value!.categoryId)?.name ?? null
})
</script>

<template>
  <div>
    <button class="btn-back" @click="router.push(`/workspaces/${wsId}`)">← タスク一覧に戻る</button>

    <p v-if="loading" class="hint">読み込み中…</p>
    <p v-else-if="error" class="error-msg">{{ error }}</p>

    <template v-else-if="task">
      <!-- Task header -->
      <div class="task-header">
        <div class="task-title-row">
          <h1 class="task-title">{{ task.title }}</h1>
          <div class="task-actions">
            <button class="btn-ghost small" @click="openEdit">編集</button>
            <button class="btn-danger small" @click="deleteTask">削除</button>
          </div>
        </div>

        <div class="meta-row">
          <span class="status-chip">{{ STATUS_LABELS[task.status] }}</span>
          <span
            class="priority-badge"
            :style="{ background: PRIORITY_COLORS[task.priority] }"
          >{{ task.priority }}</span>
          <span v-if="task.dueDate" class="meta-item">📅 {{ formatDate(task.dueDate) }}</span>
          <span v-if="categoryName" class="meta-item cat">📂 {{ categoryName }}</span>
        </div>

        <!-- Tags -->
        <div v-if="task.tags?.length" class="tag-row">
          <span
            v-for="tag in task.tags"
            :key="tag.tagId"
            class="tag-chip"
            :style="{ background: tag.color }"
          >{{ tag.name }}</span>
        </div>

        <!-- Assignees -->
        <div v-if="task.assignees?.length" class="assignee-row">
          <span class="meta-label">担当者:</span>
          <span v-for="a in task.assignees" :key="a.userId" class="assignee">{{ a.displayName }}</span>
        </div>

        <!-- Description -->
        <div v-if="task.description" class="task-desc">{{ task.description }}</div>
      </div>

      <!-- Edit modal -->
      <div v-if="editing" class="modal-backdrop" @click.self="editing = false">
        <div class="modal">
          <h2 class="modal-title">タスクを編集</h2>

          <div class="field">
            <label>タイトル *</label>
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
                <option value="none">-</option>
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

          <p v-if="editError" class="error-msg">{{ editError }}</p>
          <div class="form-actions">
            <button class="btn-ghost" @click="editing = false">キャンセル</button>
            <button class="btn-primary" :disabled="saving" @click="saveEdit">
              {{ saving ? '保存中…' : '保存' }}
            </button>
          </div>
        </div>
      </div>

      <!-- Subtasks -->
      <section class="section">
        <h2 class="section-title">サブタスク</h2>
        <ul v-if="task.subtasks?.length" class="subtask-list">
          <li v-for="sub in task.subtasks" :key="sub.taskId" class="subtask-item">
            <span class="subtask-status-chip">{{ STATUS_LABELS[sub.status] ?? sub.status }}</span>
            <span
              class="subtask-title"
              @click="router.push(`/workspaces/${wsId}/tasks/${sub.taskId}`)"
            >{{ sub.title }}</span>
          </li>
        </ul>
        <div class="add-row">
          <input
            v-model="newSubtaskTitle"
            type="text"
            placeholder="サブタスクを追加…"
            maxlength="200"
            @keyup.enter="addSubtask"
          />
          <button class="btn-primary small" :disabled="addingSubtask" @click="addSubtask">追加</button>
        </div>
      </section>

      <!-- Comments -->
      <section class="section">
        <h2 class="section-title">コメント ({{ comments.length }})</h2>

        <ul class="comment-list">
          <li v-for="c in comments" :key="c.commentId" class="comment-item">
            <div class="comment-header">
              <span class="comment-author">{{ c.createdBy }}</span>
              <span class="comment-date">{{ formatDateTime(c.createdAt) }}</span>
              <div class="comment-actions">
                <button class="btn-ghost tiny" @click="startEditComment(c)">編集</button>
                <button class="btn-danger tiny" @click="deleteComment(c)">削除</button>
              </div>
            </div>
            <template v-if="editingCmt === c.commentId">
              <textarea
                v-model="editCmtContent"
                rows="3"
                class="comment-textarea"
                maxlength="5000"
              />
              <div class="form-actions">
                <button class="btn-ghost small" @click="editingCmt = null">キャンセル</button>
                <button class="btn-primary small" @click="saveComment(c)">保存</button>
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
            class="comment-textarea"
            placeholder="コメントを追加…"
            maxlength="5000"
          />
          <p v-if="commentError" class="error-msg">{{ commentError }}</p>
          <button
            class="btn-primary small"
            :disabled="submittingCmt || !newComment.trim()"
            @click="postComment"
          >
            {{ submittingCmt ? '投稿中…' : '投稿' }}
          </button>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.btn-back {
  background: none;
  border: none;
  color: #4f81ff;
  font-size: 0.85rem;
  cursor: pointer;
  padding: 0;
  margin-bottom: 1rem;
  display: block;
}

.task-header {
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: 8px;
  padding: 1.25rem;
  margin-bottom: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.task-title-row { display: flex; align-items: flex-start; gap: 0.75rem; }
.task-title { font-size: 1.25rem; font-weight: 700; margin: 0; flex: 1; color: var(--color-heading); }
.task-actions { display: flex; gap: 0.4rem; flex-shrink: 0; }

.meta-row { display: flex; flex-wrap: wrap; gap: 0.4rem; align-items: center; }
.status-chip {
  font-size: 0.75rem;
  padding: 0.15rem 0.5rem;
  border-radius: 3px;
  background: var(--color-background-mute);
  border: 1px solid var(--color-border);
  color: var(--color-text);
}
.priority-badge { font-size: 0.7rem; padding: 0.15rem 0.4rem; border-radius: 3px; color: #fff; }
.meta-item { font-size: 0.8rem; color: var(--color-text); }
.cat { color: #7c3aed; }

.tag-row { display: flex; flex-wrap: wrap; gap: 0.35rem; }
.tag-chip { font-size: 0.7rem; padding: 0.15rem 0.45rem; border-radius: 3px; color: #fff; }

.assignee-row { display: flex; align-items: center; gap: 0.4rem; flex-wrap: wrap; }
.meta-label { font-size: 0.8rem; color: var(--color-text); }
.assignee {
  font-size: 0.75rem;
  padding: 0.1rem 0.4rem;
  border-radius: 3px;
  background: var(--color-background-mute);
  border: 1px solid var(--color-border);
  color: var(--color-text);
}

.task-desc {
  font-size: 0.875rem;
  color: var(--color-text);
  white-space: pre-wrap;
  border-top: 1px solid var(--color-border);
  padding-top: 0.75rem;
}

.section {
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: 8px;
  padding: 1.25rem;
  margin-bottom: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.section-title { font-size: 0.95rem; font-weight: 700; margin: 0; color: var(--color-heading); }

/* Subtasks */
.subtask-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 0.35rem; }
.subtask-item { display: flex; align-items: center; gap: 0.5rem; }
.subtask-status-chip {
  font-size: 0.7rem;
  padding: 0.1rem 0.35rem;
  border-radius: 3px;
  background: var(--color-background-mute);
  border: 1px solid var(--color-border);
  color: var(--color-text);
  flex-shrink: 0;
}
.subtask-title {
  font-size: 0.875rem;
  color: #4f81ff;
  cursor: pointer;
  text-decoration: underline;
}

/* Comments */
.comment-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 0.75rem; }
.comment-item {
  border: 1px solid var(--color-border);
  border-radius: 6px;
  padding: 0.75rem;
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}
.comment-header { display: flex; align-items: center; gap: 0.5rem; }
.comment-author { font-size: 0.8rem; font-weight: 600; color: var(--color-heading); flex: 1; }
.comment-date   { font-size: 0.72rem; color: #9e9e9e; }
.comment-actions { display: flex; gap: 0.25rem; }
.comment-body { font-size: 0.875rem; color: var(--color-text); margin: 0; white-space: pre-wrap; }
.comment-textarea {
  width: 100%;
  padding: 0.5rem;
  border: 1px solid var(--color-border);
  border-radius: 4px;
  background: var(--color-background);
  color: var(--color-text);
  font-size: 0.875rem;
  font-family: inherit;
  resize: vertical;
  box-sizing: border-box;
}

.new-comment { display: flex; flex-direction: column; gap: 0.5rem; }
.add-row { display: flex; gap: 0.5rem; align-items: center; }
.add-row input {
  flex: 1;
  padding: 0.4rem 0.6rem;
  border: 1px solid var(--color-border);
  border-radius: 4px;
  background: var(--color-background);
  color: var(--color-text);
  font-size: 0.875rem;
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
  max-width: 560px;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.modal-title { font-size: 1rem; font-weight: 700; margin: 0; }
.field { display: flex; flex-direction: column; gap: 0.25rem; }
.field label { font-size: 0.8rem; font-weight: 500; }
.field input, .field textarea, .field select {
  padding: 0.4rem 0.6rem;
  border: 1px solid var(--color-border);
  border-radius: 4px;
  background: var(--color-background);
  color: var(--color-text);
  font-size: 0.875rem;
  font-family: inherit;
}
.field-row { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 0.75rem; }
.form-actions { display: flex; justify-content: flex-end; gap: 0.5rem; }
.error-msg { color: #e05252; font-size: 0.8rem; margin: 0; }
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
.tiny  { font-size: 0.72rem; padding: 0.2rem 0.45rem; }
</style>
