<script setup lang="ts">
import { onMounted } from 'vue'
import { useNotificationStore } from '@/stores/notification'

const store = useNotificationStore()

onMounted(() => store.fetchAll())

function formatDate(ts: number) {
  return new Date(ts * 1000).toLocaleString('ja-JP')
}

async function markOne(id: string) {
  await store.markRead([id])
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
        :class="{ unread: !n.isRead }"
        :role="!n.isRead ? 'button' : undefined"
        :tabindex="!n.isRead ? 0 : undefined"
        :aria-label="!n.isRead ? `${n.title}（未読）既読にする` : n.title"
        @click="!n.isRead && markOne(n.notificationId)"
        @keydown.enter="!n.isRead && markOne(n.notificationId)"
        @keydown.space.prevent="!n.isRead && markOne(n.notificationId)"
      >
        <div class="notif-title">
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
}
.notif-item.unread {
  border-left: 3px solid var(--accent);
  cursor: pointer;
  background: var(--accent-light);
}
.notif-title { font-size: 0.9rem; font-weight: 600; color: var(--color-heading); display: flex; align-items: center; gap: 0.4rem; }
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
