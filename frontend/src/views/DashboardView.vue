<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { dashboard as dashApi } from '@/api/client'
import type { DashboardResponse, Task } from '@/api/types'

const router   = useRouter()
const loading  = ref(true)
const data     = ref<DashboardResponse | null>(null)

onMounted(async () => {
  try {
    data.value = await dashApi.get()
  } finally {
    loading.value = false
  }
})

function formatDate(ts: number | undefined) {
  if (!ts) return ''
  return new Date(ts * 1000).toLocaleDateString('ja-JP', { month: 'short', day: 'numeric' })
}

const STATUS_LABELS: Record<string, string> = {
  todo: '未着手', in_progress: '進行中', in_review: 'レビュー中', done: '完了', cancelled: 'キャンセル',
}

const STATUS_STYLES: Record<string, { bg: string; color: string }> = {
  todo:        { bg: '#f1f5f9', color: '#64748b' },
  in_progress: { bg: '#eff6ff', color: '#2563eb' },
  in_review:   { bg: '#f5f3ff', color: '#7c3aed' },
  done:        { bg: '#f0fdf4', color: '#16a34a' },
  cancelled:   { bg: '#fef2f2', color: '#dc2626' },
}

const PRIORITY_STYLES: Record<string, { color: string; label: string }> = {
  none:   { color: '#94a3b8', label: '-' },
  low:    { color: '#22c55e', label: '低' },
  medium: { color: '#f59e0b', label: '中' },
  high:   { color: '#ef4444', label: '高' },
  urgent: { color: '#b91c1c', label: '緊急' },
}

function goTask(task: Task) {
  router.push(`/workspaces/${task.workspaceId}/tasks/${task.taskId}`)
}

function isOverdue(ts: number | undefined) {
  if (!ts) return false
  return ts * 1000 < Date.now()
}
</script>

<template>
  <div class="dashboard">
    <!-- Header -->
    <div class="page-header">
      <div>
        <h1 class="page-title">ダッシュボード</h1>
        <p class="page-desc">今日の状況を確認しましょう</p>
      </div>
    </div>

    <!-- Loading skeleton -->
    <div v-if="loading" class="skeleton-grid">
      <div class="skeleton-card" v-for="i in 3" :key="i"></div>
    </div>

    <template v-else-if="data">
      <!-- Stat cards -->
      <div class="stats-grid">
        <div class="stat-card stat-orange">
          <div class="stat-icon">📅</div>
          <div class="stat-body">
            <p class="stat-label">今日の期限</p>
            <p class="stat-value">{{ data.stats.dueTodayCount }}</p>
          </div>
        </div>
        <div class="stat-card stat-indigo">
          <div class="stat-icon">◫</div>
          <div class="stat-body">
            <p class="stat-label">ワークスペース</p>
            <p class="stat-value">{{ data.stats.workspaceCount }}</p>
          </div>
        </div>
        <div class="stat-card stat-violet">
          <div class="stat-icon">◉</div>
          <div class="stat-body">
            <p class="stat-label">未読通知</p>
            <p class="stat-value">{{ data.stats.unreadNotifications }}</p>
          </div>
        </div>
      </div>

      <!-- My tasks -->
      <div class="section">
        <div class="section-header">
          <h2 class="section-title">自分のタスク</h2>
          <span class="section-count">{{ data.myTasks.length }}件</span>
        </div>

        <div v-if="!data.myTasks.length" class="empty-state">
          <div class="empty-icon">✓</div>
          <p class="empty-title">割り当てられたタスクはありません</p>
          <p class="empty-desc">ワークスペースでタスクを確認しましょう</p>
        </div>

        <ul v-else class="task-list">
          <li
            v-for="task in data.myTasks"
            :key="task.taskId"
            class="task-card"
            role="button"
            tabindex="0"
            :aria-label="`${task.title} の詳細を開く`"
            @click="goTask(task)"
            @keydown.enter="goTask(task)"
            @keydown.space.prevent="goTask(task)"
          >
            <!-- Priority stripe -->
            <div
              class="priority-stripe"
              :style="{ background: PRIORITY_STYLES[task.priority]?.color ?? '#94a3b8' }"
            ></div>

            <div class="task-content">
              <div class="task-top">
                <span class="task-title">{{ task.title }}</span>
                <span
                  class="status-chip"
                  :style="STATUS_STYLES[task.status] ? { background: STATUS_STYLES[task.status]!.bg, color: STATUS_STYLES[task.status]!.color } : {}"
                >{{ STATUS_LABELS[task.status] ?? task.status }}</span>
              </div>

              <div class="task-meta">
                <span
                  v-if="task.dueDate"
                  class="meta-tag"
                  :class="{ overdue: isOverdue(task.dueDate) }"
                >
                  📅 {{ formatDate(task.dueDate) }}
                  <span v-if="isOverdue(task.dueDate)" class="overdue-label">期限超過</span>
                </span>
                <span
                  class="priority-tag"
                  :style="{ color: PRIORITY_STYLES[task.priority]?.color }"
                >{{ PRIORITY_STYLES[task.priority]?.label }}</span>
              </div>
            </div>

            <div class="task-arrow">›</div>
          </li>
        </ul>
      </div>
    </template>
  </div>
</template>

<style scoped>
.dashboard { max-width: 800px; }

/* Header */
.page-header { display: flex; align-items: flex-start; justify-content: space-between; margin-bottom: 1.5rem; }
.page-title { font-size: 1.375rem; font-weight: 700; color: var(--color-heading); letter-spacing: -0.02em; }
.page-desc { font-size: 0.8125rem; color: var(--color-text); margin-top: 0.125rem; }

/* Skeleton */
.skeleton-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin-bottom: 1.5rem; }
.skeleton-card {
  height: 80px;
  background: linear-gradient(90deg, #e8eaf0 25%, #f0f2f8 50%, #e8eaf0 75%);
  background-size: 200% 100%;
  animation: shimmer 1.4s infinite;
  border-radius: var(--radius-lg, 12px);
}
@keyframes shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }

/* Stat cards */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 1rem;
  margin-bottom: 2rem;
}
.stat-card {
  display: flex;
  align-items: center;
  gap: 0.875rem;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg, 12px);
  padding: 1.125rem 1.25rem;
  box-shadow: var(--shadow-sm);
  transition: box-shadow 0.2s;
}
.stat-card:hover { box-shadow: var(--shadow-md); }
.stat-icon {
  width: 42px;
  height: 42px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: var(--radius-md, 8px);
  font-size: 1.1rem;
  flex-shrink: 0;
}
.stat-orange .stat-icon { background: #fff7ed; }
.stat-indigo .stat-icon { background: #eef2ff; }
.stat-violet .stat-icon { background: #f5f3ff; }

.stat-body {}
.stat-label { font-size: 0.75rem; color: var(--color-text); font-weight: 500; }
.stat-value { font-size: 1.75rem; font-weight: 700; letter-spacing: -0.03em; line-height: 1.2; }
.stat-orange .stat-value { color: #ea580c; }
.stat-indigo .stat-value { color: var(--accent); }
.stat-violet .stat-value { color: #7c3aed; }

/* Section */
.section { }
.section-header {
  display: flex;
  align-items: center;
  gap: 0.625rem;
  margin-bottom: 0.875rem;
}
.section-title { font-size: 0.9375rem; font-weight: 600; color: var(--color-heading); }
.section-count {
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--color-text);
  background: var(--color-background-mute);
  padding: 0.125rem 0.5rem;
  border-radius: var(--radius-full, 9999px);
}

/* Empty state */
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.5rem;
  padding: 3rem 2rem;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg, 12px);
  text-align: center;
}
.empty-icon {
  width: 48px;
  height: 48px;
  background: var(--success-light, #ecfdf5);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 1.25rem;
  color: var(--success);
  font-weight: 700;
  margin-bottom: 0.25rem;
}
.empty-title { font-size: 0.9rem; font-weight: 600; color: var(--color-heading); }
.empty-desc { font-size: 0.8125rem; color: var(--color-text); }

/* Task list */
.task-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 0.5rem; }

.task-card {
  display: flex;
  align-items: center;
  gap: 0;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg, 12px);
  cursor: pointer;
  transition: border-color 0.15s, box-shadow 0.15s, transform 0.1s;
  overflow: hidden;
}
.task-card:hover {
  border-color: var(--accent-border, #c5c7f5);
  box-shadow: var(--shadow-sm);
  transform: translateY(-1px);
}
.task-card:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.priority-stripe {
  width: 3px;
  align-self: stretch;
  flex-shrink: 0;
  border-radius: 0;
}

.task-content {
  flex: 1;
  min-width: 0;
  padding: 0.75rem 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.task-top {
  display: flex;
  align-items: flex-start;
  gap: 0.625rem;
  justify-content: space-between;
}

.task-title {
  font-size: 0.875rem;
  font-weight: 600;
  color: var(--color-heading);
  flex: 1;
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.status-chip {
  font-size: 0.7rem;
  font-weight: 600;
  padding: 0.2rem 0.5rem;
  border-radius: var(--radius-full, 9999px);
  white-space: nowrap;
  flex-shrink: 0;
}

.task-meta {
  display: flex;
  align-items: center;
  gap: 0.625rem;
}

.meta-tag {
  font-size: 0.75rem;
  color: var(--color-text);
  display: flex;
  align-items: center;
  gap: 0.25rem;
}
.meta-tag.overdue { color: var(--danger); }
.overdue-label {
  background: var(--danger);
  color: #fff;
  font-size: 0.65rem;
  padding: 0.1rem 0.35rem;
  border-radius: var(--radius-full);
  font-weight: 600;
}

.priority-tag {
  font-size: 0.75rem;
  font-weight: 600;
}

.task-arrow {
  padding: 0 1rem;
  font-size: 1.125rem;
  color: var(--color-text);
  opacity: 0.4;
}

/* Responsive */
@media (max-width: 640px) {
  .stats-grid { grid-template-columns: 1fr 1fr; }
  .stats-grid .stat-card:last-child { grid-column: 1 / -1; }
}
</style>
