<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useNotificationStore } from '@/stores/notification'

const store  = useNotificationStore()
const router = useRouter()

onMounted(() => store.fetchAll())

function formatDate(ts: number) {
  return new Date(ts * 1000).toLocaleString('ja-JP')
}

function notifIcon(type: string): string {
  const icons: Record<string, string> = {
    reminder:            '⏰',
    task_overdue:        '📅',
    comment_added:       '💬',
    task_status_changed: '🔄',
    task_assigned:       '👤',
    workspace_invited:   '📨',
  }
  return icons[type] ?? '🔔'
}

async function openNotif(n: { notificationId: string; isRead: boolean; metadata?: Record<string, string> }) {
  if (!n.isRead) {
    await store.markRead([n.notificationId])
  }
  const { taskId, workspaceId } = n.metadata ?? {}
  if (workspaceId && taskId) {
    router.push(`/workspaces/${workspaceId}/tasks/${taskId}`).catch(() => {})
  } else if (workspaceId) {
    router.push(`/workspaces/${workspaceId}`).catch(() => {})
  }
}
</script>

<template>
  <div>
    <div class="header-row">
      <h1 class="page-title">通知</h1>
      <button
        v-if="store.unreadCount > 0"
        class="btn-ghost small"
        @click="store.markAllRead()"
      >
        すべて既読にする
      </button>
    </div>

    <p v-if="store.loading" class="hint" role="status" aria-live="polite">読み込み中…</p>

    <div v-else-if="!store.list.length" class="empty-hint" role="status">通知はありません。</div>

    <ul v-else class="notif-list" aria-label="通知一覧">
      <li
        v-for="n in store.list"
        :key="n.notificationId"
        class="notif-item"
        :class="{ unread: !n.isRead, navigable: !!(n.metadata?.taskId) }"
        role="button"
        tabindex="0"
        :aria-label="`${n.title}${!n.isRead ? '（未読）' : ''}`"
        @click="openNotif(n)"
        @keydown.enter="openNotif(n)"
        @keydown.space.prevent="openNotif(n)"
      >
        <div class="notif-title">
          <span class="notif-icon" aria-hidden="true">{{ notifIcon(n.type) }}</span>
          {{ n.title }}
          <span v-if="!n.isRead" class="unread-dot" aria-hidden="true"></span>
        </div>
        <div class="notif-body">{{ n.body }}</div>
        <div class="notif-date">{{ formatDate(n.createdAt) }}</div>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.header-row { display: flex; align-items: center; gap: 1rem; margin-bottom: 1.25rem; }
.page-title { font-size: 1.25rem; font-weight: 700; margin: 0; color: var(--color-heading); flex: 1; }

.notif-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 0.5rem; }
.notif-item {
  padding: 0.85rem 1rem;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background: var(--color-background-soft);
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  cursor: default;
  transition: box-shadow 0.12s, background 0.12s;
}
.notif-item.navigable { cursor: pointer; }
.notif-item.navigable:hover { box-shadow: var(--shadow-sm); background: var(--color-background-mute); }
.notif-item.unread {
  border-left: 3px solid var(--accent);
  background: var(--accent-light);
}
.notif-item.unread:hover { background: var(--accent-light); }
.notif-title { font-size: 0.9rem; font-weight: 600; color: var(--color-heading); display: flex; align-items: center; gap: 0.4rem; }
.notif-icon { font-size: 1rem; line-height: 1; flex-shrink: 0; }
.unread-dot {
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--accent);
  flex-shrink: 0;
}
.notif-body  { font-size: 0.8rem; color: var(--color-text); }
.notif-date  { font-size: 0.75rem; color: #9e9e9e; }

.hint { color: var(--color-text); font-size: 0.875rem; }
.empty-hint { font-size: 0.875rem; color: var(--color-text); padding: 1.5rem 0; }
.btn-ghost {
  padding: 0.35rem 0.7rem;
  background: transparent;
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md);
  font-size: 0.8rem;
  color: var(--color-text);
  cursor: pointer;
  transition: all 0.12s;
}
.btn-ghost:hover { background: var(--color-background-mute); border-color: var(--color-border-hover); }
</style>
