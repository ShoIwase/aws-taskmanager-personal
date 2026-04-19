<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Task, TaskStatus, TaskPriority } from '@/api/types'

const props = defineProps<{
  tasks:      Task[]
  wsId:       string
  loading:    boolean
}>()

const emit = defineEmits<{
  'status-change': [task: Task, newStatus: TaskStatus]
  'edit':          [task: Task]
  'delete':        [task: Task]
  'open':          [task: Task]
}>()

// ── Drag state ────────────────────────────────────────────────────────────────
const draggingTaskId = ref<string | null>(null)
const dragOverCol    = ref<TaskStatus | null>(null)

function onDragStart(e: DragEvent, task: Task) {
  draggingTaskId.value = task.taskId
  e.dataTransfer!.effectAllowed = 'move'
  e.dataTransfer!.setData('text/plain', task.taskId)
}

function onDragEnd() {
  draggingTaskId.value = null
  dragOverCol.value    = null
}

function onDragOver(e: DragEvent, status: TaskStatus) {
  e.preventDefault()
  e.dataTransfer!.dropEffect = 'move'
  dragOverCol.value = status
}

function onDragLeave(e: DragEvent) {
  const el = e.currentTarget as HTMLElement
  if (!el.contains(e.relatedTarget as Node)) dragOverCol.value = null
}

function onDrop(e: DragEvent, status: TaskStatus) {
  e.preventDefault()
  dragOverCol.value = null
  const taskId = e.dataTransfer!.getData('text/plain')
  const task   = props.tasks.find(t => t.taskId === taskId)
  if (task && task.status !== status) emit('status-change', task, status)
  draggingTaskId.value = null
}

// ── Columns ───────────────────────────────────────────────────────────────────
const COLUMNS: { status: TaskStatus; label: string; color: string; bg: string }[] = [
  { status: 'todo',        label: '未着手',    color: '#64748b', bg: '#f1f5f9' },
  { status: 'in_progress', label: '進行中',    color: '#2563eb', bg: '#eff6ff' },
  { status: 'in_review',   label: 'レビュー中', color: '#7c3aed', bg: '#f5f3ff' },
  { status: 'done',        label: '完了',      color: '#16a34a', bg: '#f0fdf4' },
  { status: 'cancelled',   label: 'キャンセル', color: '#dc2626', bg: '#fef2f2' },
]

const tasksByStatus = computed(() => {
  const map: Record<TaskStatus, Task[]> = {
    todo: [], in_progress: [], in_review: [], done: [], cancelled: [],
  }
  props.tasks.filter(t => !t.parentId).forEach(t => {
    if (map[t.status]) map[t.status].push(t)
  })
  return map
})

// ── UI helpers ────────────────────────────────────────────────────────────────
const PRIORITY_COLORS: Record<TaskPriority, string> = {
  none: '#94a3b8', low: '#22c55e', medium: '#f59e0b', high: '#ef4444', urgent: '#b91c1c',
}
const PRIORITY_LABELS: Record<TaskPriority, string> = {
  none: '-', low: '低', medium: '中', high: '高', urgent: '緊急',
}

function formatDate(ts: number | undefined) {
  if (!ts) return ''
  return new Date(ts * 1000).toLocaleDateString('ja-JP', { month: 'short', day: 'numeric' })
}
function isOverdue(ts: number | undefined) {
  return !!ts && ts * 1000 < Date.now()
}
</script>

<template>
  <div class="kanban-wrap">
    <div v-if="loading" class="kanban-loading">
      <div v-for="i in 5" :key="i" class="kanban-skeleton-col">
        <div class="skeleton-header"></div>
        <div v-for="j in 3" :key="j" class="skeleton-card"></div>
      </div>
    </div>

    <div v-else class="kanban-board">
      <div
        v-for="col in COLUMNS"
        :key="col.status"
        class="kanban-col"
        :class="{ 'drag-over': dragOverCol === col.status }"
        @dragover="onDragOver($event, col.status)"
        @dragleave="onDragLeave($event)"
        @drop="onDrop($event, col.status)"
      >
        <!-- Column header -->
        <div class="col-header">
          <span class="col-dot" :style="{ background: col.color }"></span>
          <span class="col-title" :style="{ color: col.color }">{{ col.label }}</span>
          <span class="col-count" :style="{ background: col.bg, color: col.color }">
            {{ tasksByStatus[col.status].length }}
          </span>
        </div>

        <!-- Cards -->
        <div class="col-cards">
          <div
            v-for="task in tasksByStatus[col.status]"
            :key="task.taskId"
            class="kanban-card"
            :class="{ dragging: draggingTaskId === task.taskId }"
            draggable="true"
            @dragstart="onDragStart($event, task)"
            @dragend="onDragEnd"
          >
            <!-- Priority stripe -->
            <div class="card-stripe" :style="{ background: PRIORITY_COLORS[task.priority] }"></div>

            <div class="card-body" @click="emit('open', task)">
              <p class="card-title">{{ task.title }}</p>

              <div v-if="task.dueDate" class="card-due" :class="{ overdue: isOverdue(task.dueDate) }">
                <svg width="10" height="10" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                  <rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/>
                  <line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>
                </svg>
                {{ formatDate(task.dueDate) }}
              </div>

              <div class="card-footer">
                <span
                  v-if="task.priority !== 'none'"
                  class="card-priority"
                  :style="{ color: PRIORITY_COLORS[task.priority] }"
                >
                  <span class="priority-dot" :style="{ background: PRIORITY_COLORS[task.priority] }"></span>
                  {{ PRIORITY_LABELS[task.priority] }}
                </span>

                <span
                  v-for="tag in (task.tags ?? []).slice(0, 2)"
                  :key="tag.tagId"
                  class="card-tag"
                  :style="{ background: tag.color }"
                >{{ tag.name }}</span>

                <span v-if="(task.subtasks ?? []).length" class="card-subtasks">
                  <svg width="10" height="10" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                    <polyline points="9 11 12 14 22 4"/>
                    <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
                  </svg>
                  {{ (task.subtasks ?? []).filter(s => s.status === 'done').length }}/{{ task.subtasks!.length }}
                </span>

                <div class="card-actions" @click.stop>
                  <button class="card-btn" title="編集" @click="emit('edit', task)">
                    <svg width="11" height="11" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/>
                      <path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/>
                    </svg>
                  </button>
                  <button class="card-btn danger" title="削除" @click="emit('delete', task)">
                    <svg width="11" height="11" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <polyline points="3 6 5 6 21 6"/>
                      <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a1 1 0 011-1h4a1 1 0 011 1v2"/>
                    </svg>
                  </button>
                </div>
              </div>
            </div>
          </div>

          <!-- Empty column placeholder -->
          <div v-if="!tasksByStatus[col.status].length" class="col-empty">
            タスクなし
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.kanban-wrap {
  overflow-x: auto;
  padding-bottom: 1rem;
}

/* Loading skeleton */
.kanban-loading {
  display: flex;
  gap: 1rem;
  min-width: max-content;
}
.kanban-skeleton-col {
  width: 240px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.skeleton-header {
  height: 36px;
  background: linear-gradient(90deg, #e8eaf0 25%, #f0f2f8 50%, #e8eaf0 75%);
  background-size: 200% 100%;
  animation: shimmer 1.4s infinite;
  border-radius: var(--radius-md);
}
.skeleton-card {
  height: 80px;
  background: linear-gradient(90deg, #e8eaf0 25%, #f0f2f8 50%, #e8eaf0 75%);
  background-size: 200% 100%;
  animation: shimmer 1.4s infinite;
  border-radius: var(--radius-lg);
}
@keyframes shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }

/* Board */
.kanban-board {
  display: flex;
  gap: 1rem;
  align-items: flex-start;
  min-width: max-content;
}

/* Column */
.kanban-col {
  width: 248px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  background: var(--color-background-mute);
  border: 2px solid transparent;
  border-radius: var(--radius-lg);
  padding: 0.625rem;
  transition: border-color 0.15s, background 0.15s;
  min-height: 200px;
}
.kanban-col.drag-over {
  border-color: var(--accent);
  background: var(--accent-light);
}

.col-header {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.25rem 0.25rem 0.375rem;
}
.col-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}
.col-title {
  flex: 1;
  font-size: 0.8rem;
  font-weight: 700;
  letter-spacing: 0.01em;
}
.col-count {
  font-size: 0.675rem;
  font-weight: 700;
  padding: 0.1rem 0.4rem;
  border-radius: var(--radius-full);
  min-width: 20px;
  text-align: center;
}

.col-cards {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  min-height: 60px;
}

.col-empty {
  font-size: 0.75rem;
  color: var(--color-text-muted);
  text-align: center;
  padding: 1.25rem 0;
  border: 1.5px dashed var(--color-border);
  border-radius: var(--radius-md);
}

/* Card */
.kanban-card {
  display: flex;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  overflow: hidden;
  cursor: grab;
  transition: box-shadow 0.15s, transform 0.1s, opacity 0.15s;
  box-shadow: var(--shadow-sm);
}
.kanban-card:hover { box-shadow: var(--shadow-md); }
.kanban-card:active { cursor: grabbing; }
.kanban-card.dragging { opacity: 0.4; transform: scale(0.97); }

.card-stripe {
  width: 3px;
  flex-shrink: 0;
  align-self: stretch;
}

.card-body {
  flex: 1;
  padding: 0.625rem 0.625rem 0.5rem;
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  cursor: pointer;
  min-width: 0;
}

.card-title {
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--color-heading);
  line-height: 1.4;
  margin: 0;
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.card-due {
  display: flex;
  align-items: center;
  gap: 0.25rem;
  font-size: 0.7rem;
  color: var(--color-text-muted);
}
.card-due.overdue { color: var(--danger); }

.card-footer {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.25rem;
  margin-top: 0.125rem;
}

.card-priority {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  font-size: 0.7rem;
  font-weight: 600;
}
.priority-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  flex-shrink: 0;
}

.card-tag {
  font-size: 0.625rem;
  font-weight: 600;
  padding: 0.1rem 0.35rem;
  border-radius: var(--radius-full);
  color: #fff;
}

.card-subtasks {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  font-size: 0.7rem;
  color: var(--color-text-muted);
  margin-left: auto;
}

.card-actions {
  display: flex;
  gap: 2px;
  margin-left: auto;
}
.card-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  background: transparent;
  border: none;
  border-radius: var(--radius-sm);
  color: var(--color-text-muted);
  cursor: pointer;
  padding: 0;
  transition: all 0.12s;
}
.card-btn:hover { background: var(--color-background-mute); color: var(--color-heading); }
.card-btn.danger:hover { background: var(--danger-light); color: var(--danger); }
</style>
