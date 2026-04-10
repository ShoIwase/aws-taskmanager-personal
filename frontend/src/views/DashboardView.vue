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
  return new Date(ts * 1000).toLocaleDateString('ja-JP')
}

const STATUS_LABELS: Record<string, string> = {
  todo: '未着手', in_progress: '進行中', in_review: 'レビュー中', done: '完了', cancelled: 'キャンセル',
}
const PRIORITY_COLORS: Record<string, string> = {
  none: '#9e9e9e', low: '#8bc34a', medium: '#ffa726', high: '#ef5350', urgent: '#b71c1c',
}

function goTask(task: Task) {
  router.push(`/workspaces/${task.workspaceId}/tasks/${task.taskId}`)
}
</script>

<template>
  <div>
    <h1 class="page-title">ダッシュボード</h1>

    <div v-if="loading" class="hint" role="status" aria-live="polite">読み込み中…</div>

    <template v-else-if="data">
      <!-- Stats -->
      <div class="stats-grid">
        <div class="stat-card">
          <div class="stat-label">今日の期限</div>
          <div class="stat-value orange">{{ data.stats.dueTodayCount }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">ワークスペース</div>
          <div class="stat-value blue">{{ data.stats.workspaceCount }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">未読通知</div>
          <div class="stat-value indigo">{{ data.stats.unreadNotifications }}</div>
        </div>
      </div>

      <!-- My tasks -->
      <h2 class="section-title">自分に割り当てられたタスク</h2>

      <div v-if="!data.myTasks.length" class="empty-hint">
        割り当てられたタスクはありません。
      </div>

      <ul v-else class="task-list" aria-label="自分に割り当てられたタスク">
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
          <div class="task-row">
            <span class="task-title">{{ task.title }}</span>
            <span
              class="priority-badge"
              :style="{ background: PRIORITY_COLORS[task.priority] ?? '#9e9e9e' }"
            >{{ task.priority }}</span>
          </div>
          <div class="task-meta">
            <span class="status-chip">{{ STATUS_LABELS[task.status] ?? task.status }}</span>
            <span v-if="task.dueDate" class="due">📅 {{ formatDate(task.dueDate) }}</span>
          </div>
        </li>
      </ul>
    </template>
  </div>
</template>

<style scoped>
.page-title { font-size: 1.25rem; font-weight: 700; margin: 0 0 1.25rem; color: var(--color-heading); }
.section-title { font-size: 1rem; font-weight: 600; margin: 1.5rem 0 0.75rem; color: var(--color-heading); }

.stats-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; }
.stat-card {
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: 8px;
  padding: 1.25rem;
}
.stat-label { font-size: 0.8rem; color: var(--color-text); margin-bottom: 0.5rem; }
.stat-value { font-size: 2rem; font-weight: 700; }
.stat-value.orange  { color: #f57c00; }
.stat-value.blue    { color: #1976d2; }
.stat-value.indigo  { color: #5c6bc0; }

.task-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 0.5rem; }
.task-card {
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: 6px;
  padding: 0.75rem 1rem;
  cursor: pointer;
  transition: border-color 0.15s;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}
.task-card:hover { border-color: #4f81ff; }
.task-row { display: flex; align-items: center; gap: 0.5rem; }
.task-title { flex: 1; font-size: 0.9rem; font-weight: 600; color: var(--color-heading); }
.priority-badge { font-size: 0.7rem; padding: 0.15rem 0.4rem; border-radius: 3px; color: #fff; }
.task-meta { display: flex; gap: 0.5rem; align-items: center; }
.status-chip {
  font-size: 0.7rem;
  padding: 0.1rem 0.4rem;
  border-radius: 3px;
  background: var(--color-background-mute);
  color: var(--color-text);
  border: 1px solid var(--color-border);
}
.due { font-size: 0.75rem; color: var(--color-text); }
.hint { color: var(--color-text); font-size: 0.875rem; }
.empty-hint { font-size: 0.875rem; color: var(--color-text); padding: 1.5rem 0; }
</style>
