<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { dashboard as dashApi } from '@/api/client'
import { useWorkspaceStore } from '@/stores/workspace'
import type { DashboardResponse, Task } from '@/api/types'

const router  = useRouter()
const wsStore = useWorkspaceStore()
const loading = ref(true)
const data    = ref<DashboardResponse | null>(null)

const DISCORD_CTA_KEY = 'tm_discord_cta_dismissed'
const discordCtaDismissed = ref(localStorage.getItem(DISCORD_CTA_KEY) === '1')

function dismissDiscordCta() {
  localStorage.setItem(DISCORD_CTA_KEY, '1')
  discordCtaDismissed.value = true
}

const showDiscordCta = computed(() =>
  !discordCtaDismissed.value && wsStore.list.length > 0
)

const firstWsId = computed(() => wsStore.list[0]?.workspaceId ?? '')

onMounted(async () => {
  await wsStore.fetchAll()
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
  router.push(`/workspaces/${task.workspaceId}/tasks/${task.taskId}`).catch(() => {})
}

function isOverdue(ts: number | undefined) {
  if (!ts) return false
  return ts * 1000 < Date.now()
}

const overdueTasks = computed(() =>
  (data.value?.myTasks ?? []).filter(t => isOverdue(t.dueDate) && t.status !== 'done' && t.status !== 'cancelled')
)
const activeTasks = computed(() =>
  (data.value?.myTasks ?? []).filter(t => !isOverdue(t.dueDate) || t.status === 'done' || t.status === 'cancelled')
)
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

    <!-- Discord CTA -->
    <Transition name="cta-fade">
      <div v-if="showDiscordCta" class="discord-cta">
        <div class="cta-icon">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
            <path d="M20.317 4.37a19.791 19.791 0 0 0-4.885-1.515.074.074 0 0 0-.079.037c-.21.375-.444.864-.608 1.25a18.27 18.27 0 0 0-5.487 0 12.64 12.64 0 0 0-.617-1.25.077.077 0 0 0-.079-.037A19.736 19.736 0 0 0 3.677 4.37a.07.07 0 0 0-.032.027C.533 9.046-.32 13.58.099 18.057a.082.082 0 0 0 .031.057 19.9 19.9 0 0 0 5.993 3.03.078.078 0 0 0 .084-.028c.462-.63.874-1.295 1.226-1.994a.076.076 0 0 0-.041-.106 13.107 13.107 0 0 1-1.872-.892.077.077 0 0 1-.008-.128 10.2 10.2 0 0 0 .372-.292.074.074 0 0 1 .077-.01c3.928 1.793 8.18 1.793 12.062 0a.074.074 0 0 1 .078.01c.12.098.246.198.373.292a.077.077 0 0 1-.006.127 12.299 12.299 0 0 1-1.873.892.077.077 0 0 0-.041.107c.36.698.772 1.362 1.225 1.993a.076.076 0 0 0 .084.028 19.839 19.839 0 0 0 6.002-3.03.077.077 0 0 0 .032-.054c.5-5.177-.838-9.674-3.549-13.66a.061.061 0 0 0-.031-.03z"/>
          </svg>
        </div>
        <div class="cta-body">
          <p class="cta-title">Discord通知を設定しましょう</p>
          <p class="cta-desc">タスクの更新・期限・リマインダーをDiscordに通知できます。</p>
        </div>
        <router-link
          v-if="firstWsId"
          :to="`/workspaces/${firstWsId}/settings`"
          class="cta-btn"
        >設定する</router-link>
        <button class="cta-close" aria-label="閉じる" @click="dismissDiscordCta">
          <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
          </svg>
        </button>
      </div>
    </Transition>

    <!-- Loading skeleton -->
    <div v-if="loading" class="skeleton-grid">
      <div class="skeleton-card" v-for="i in 3" :key="i"></div>
    </div>

    <template v-else-if="data">
      <!-- Stat cards -->
      <div class="stats-grid">
        <div class="stat-card stat-orange">
          <div class="stat-icon">
            <svg width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.75" viewBox="0 0 24 24">
              <rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/>
              <line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>
            </svg>
          </div>
          <div class="stat-body">
            <p class="stat-label">今日の期限</p>
            <p class="stat-value">{{ data.stats.dueTodayCount }}</p>
          </div>
        </div>
        <div class="stat-card stat-indigo">
          <div class="stat-icon">
            <svg width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.75" viewBox="0 0 24 24">
              <polygon points="12 2 2 7 12 12 22 7 12 2"/>
              <polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>
            </svg>
          </div>
          <div class="stat-body">
            <p class="stat-label">ワークスペース</p>
            <p class="stat-value">{{ data.stats.workspaceCount }}</p>
          </div>
        </div>
        <div class="stat-card stat-violet">
          <div class="stat-icon">
            <svg width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.75" viewBox="0 0 24 24">
              <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/>
              <path d="M13.73 21a2 2 0 0 1-3.46 0"/>
            </svg>
          </div>
          <div class="stat-body">
            <p class="stat-label">未読通知</p>
            <p class="stat-value">{{ data.stats.unreadNotifications }}</p>
          </div>
        </div>
      </div>

      <!-- Overdue tasks -->
      <div v-if="overdueTasks.length" class="section overdue-section">
        <div class="section-header">
          <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" class="overdue-icon">
            <circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>
          </svg>
          <h2 class="section-title overdue-title">期限超過</h2>
          <span class="section-count overdue-count">{{ overdueTasks.length }}件</span>
        </div>
        <ul class="task-list">
          <li
            v-for="task in overdueTasks"
            :key="task.taskId"
            class="task-card overdue-card"
            role="button"
            tabindex="0"
            :aria-label="`${task.title} の詳細を開く`"
            @click="goTask(task)"
            @keydown.enter="goTask(task)"
            @keydown.space.prevent="goTask(task)"
          >
            <div class="priority-stripe" :style="{ background: PRIORITY_STYLES[task.priority]?.color ?? '#94a3b8' }"></div>
            <div class="task-content">
              <div class="task-top">
                <span class="task-title">{{ task.title }}</span>
                <span class="status-chip" :style="STATUS_STYLES[task.status] ? { background: STATUS_STYLES[task.status]!.bg, color: STATUS_STYLES[task.status]!.color } : {}">
                  {{ STATUS_LABELS[task.status] ?? task.status }}
                </span>
              </div>
              <div class="task-meta">
                <span class="meta-tag overdue">
                  <svg width="11" height="11" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                    <rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/>
                    <line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>
                  </svg>
                  {{ formatDate(task.dueDate) }}
                  <span class="overdue-label">期限超過</span>
                </span>
                <span class="priority-tag" :style="{ color: PRIORITY_STYLES[task.priority]?.color }">
                  {{ PRIORITY_STYLES[task.priority]?.label }}
                </span>
              </div>
            </div>
            <div class="task-arrow">
              <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                <polyline points="9 18 15 12 9 6"/>
              </svg>
            </div>
          </li>
        </ul>
      </div>

      <!-- My tasks -->
      <div class="section">
        <div class="section-header">
          <h2 class="section-title">自分のタスク</h2>
          <span class="section-count">{{ activeTasks.length }}件</span>
        </div>

        <div v-if="!activeTasks.length && !overdueTasks.length" class="empty-state">
          <div class="empty-icon">
            <svg width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <polyline points="20 6 9 17 4 12"/>
            </svg>
          </div>
          <p class="empty-title">割り当てられたタスクはありません</p>
          <p class="empty-desc">ワークスペースでタスクを確認しましょう</p>
        </div>
        <div v-else-if="!activeTasks.length" class="empty-state-sm">
          期限内のタスクはありません
        </div>

        <ul v-else class="task-list">
          <li
            v-for="task in activeTasks"
            :key="task.taskId"
            class="task-card"
            role="button"
            tabindex="0"
            :aria-label="`${task.title} の詳細を開く`"
            @click="goTask(task)"
            @keydown.enter="goTask(task)"
            @keydown.space.prevent="goTask(task)"
          >
            <div class="priority-stripe" :style="{ background: PRIORITY_STYLES[task.priority]?.color ?? '#94a3b8' }"></div>
            <div class="task-content">
              <div class="task-top">
                <span class="task-title">{{ task.title }}</span>
                <span
                  class="status-chip"
                  :style="STATUS_STYLES[task.status] ? { background: STATUS_STYLES[task.status]!.bg, color: STATUS_STYLES[task.status]!.color } : {}"
                >{{ STATUS_LABELS[task.status] ?? task.status }}</span>
              </div>
              <div class="task-meta">
                <span v-if="task.dueDate" class="meta-tag">
                  <svg width="11" height="11" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                    <rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/>
                    <line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>
                  </svg>
                  {{ formatDate(task.dueDate) }}
                </span>
                <span class="priority-tag" :style="{ color: PRIORITY_STYLES[task.priority]?.color }">
                  {{ PRIORITY_STYLES[task.priority]?.label }}
                </span>
              </div>
            </div>
            <div class="task-arrow">
              <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                <polyline points="9 18 15 12 9 6"/>
              </svg>
            </div>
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

/* Discord CTA */
.discord-cta {
  display: flex;
  align-items: center;
  gap: 0.875rem;
  background: linear-gradient(135deg, rgba(91,95,222,0.08) 0%, rgba(124,58,237,0.06) 100%);
  border: 1px solid rgba(91,95,222,0.2);
  border-radius: var(--radius-lg);
  padding: 0.875rem 1rem;
  margin-bottom: 1.25rem;
}
.cta-icon {
  width: 36px;
  height: 36px;
  background: #5865f2;
  border-radius: var(--radius-md);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  flex-shrink: 0;
}
.cta-body { flex: 1; min-width: 0; }
.cta-title { font-size: 0.875rem; font-weight: 600; color: var(--color-heading); margin: 0 0 0.125rem; }
.cta-desc { font-size: 0.75rem; color: var(--color-text); margin: 0; }
.cta-btn {
  padding: 0.375rem 0.75rem;
  background: var(--accent);
  color: #fff;
  border-radius: var(--radius-md);
  font-size: 0.8rem;
  font-weight: 600;
  text-decoration: none;
  white-space: nowrap;
  flex-shrink: 0;
  transition: opacity 0.15s;
}
.cta-btn:hover { opacity: 0.88; }
.cta-close {
  width: 28px;
  height: 28px;
  background: transparent;
  border: none;
  border-radius: var(--radius-sm);
  color: var(--color-text-muted);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: background 0.12s, color 0.12s;
}
.cta-close:hover { background: var(--color-background-mute); color: var(--color-heading); }

.cta-fade-enter-active, .cta-fade-leave-active { transition: opacity 0.2s, transform 0.2s; }
.cta-fade-enter-from, .cta-fade-leave-to { opacity: 0; transform: translateY(-6px); }

/* Skeleton */
.skeleton-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin-bottom: 1.5rem; }
.skeleton-card {
  height: 80px;
  background: linear-gradient(90deg, #e8eaf0 25%, #f0f2f8 50%, #e8eaf0 75%);
  background-size: 200% 100%;
  animation: shimmer 1.4s infinite;
  border-radius: var(--radius-lg);
}
@keyframes shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }

/* Stat cards */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 1rem;
  margin-bottom: 1.5rem;
}
.stat-card {
  display: flex;
  align-items: center;
  gap: 0.875rem;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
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
  border-radius: var(--radius-md);
  flex-shrink: 0;
}
.stat-orange .stat-icon { background: #fff7ed; color: #ea580c; }
.stat-indigo .stat-icon { background: #eef2ff; color: var(--accent); }
.stat-violet .stat-icon { background: #f5f3ff; color: #7c3aed; }

.stat-label { font-size: 0.75rem; color: var(--color-text); font-weight: 500; }
.stat-value { font-size: 1.75rem; font-weight: 700; letter-spacing: -0.03em; line-height: 1.2; }
.stat-orange .stat-value { color: #ea580c; }
.stat-indigo .stat-value { color: var(--accent); }
.stat-violet .stat-value { color: #7c3aed; }

/* Section */
.section { margin-bottom: 1.5rem; }
.section-header {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 0.875rem;
}
.section-title { font-size: 0.9375rem; font-weight: 600; color: var(--color-heading); }
.section-count {
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--color-text);
  background: var(--color-background-mute);
  padding: 0.125rem 0.5rem;
  border-radius: var(--radius-full);
}

/* Overdue section */
.overdue-section { }
.overdue-icon { color: var(--danger); flex-shrink: 0; }
.overdue-title { color: var(--danger) !important; }
.overdue-count { background: var(--danger-light) !important; color: var(--danger) !important; }
.overdue-card {
  border-color: rgba(220, 38, 38, 0.25) !important;
  background: rgba(254, 242, 242, 0.5) !important;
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
  border-radius: var(--radius-lg);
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
  color: var(--success);
  margin-bottom: 0.25rem;
}
.empty-title { font-size: 0.9rem; font-weight: 600; color: var(--color-heading); }
.empty-desc { font-size: 0.8125rem; color: var(--color-text); }
.empty-state-sm {
  font-size: 0.8125rem;
  color: var(--color-text-muted);
  text-align: center;
  padding: 1rem;
  border: 1.5px dashed var(--color-border);
  border-radius: var(--radius-md);
}

/* Task list */
.task-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 0.5rem; }

.task-card {
  display: flex;
  align-items: center;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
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

.priority-stripe { width: 3px; align-self: stretch; flex-shrink: 0; }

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
  border-radius: var(--radius-full);
  white-space: nowrap;
  flex-shrink: 0;
}

.task-meta { display: flex; align-items: center; gap: 0.625rem; }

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

.priority-tag { font-size: 0.75rem; font-weight: 600; }

.task-arrow {
  padding: 0 1rem;
  color: var(--color-text-muted);
  opacity: 0.5;
  display: flex;
  align-items: center;
}

/* Responsive */
@media (max-width: 640px) {
  .stats-grid { grid-template-columns: 1fr 1fr; }
  .stats-grid .stat-card:last-child { grid-column: 1 / -1; }
  .discord-cta { flex-wrap: wrap; }
}
</style>
