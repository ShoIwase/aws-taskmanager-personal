import { ref, computed } from 'vue'
import { defineStore } from 'pinia'
import { notifications as notifApi } from '@/api/client'
import type { Notification } from '@/api/types'

export const useNotificationStore = defineStore('notification', () => {
  const list    = ref<Notification[]>([])
  const loading = ref(false)

  const unreadCount = computed(() => list.value.filter(n => !n.isRead).length)

  async function fetchAll(limit = 50): Promise<void> {
    loading.value = true
    try {
      const resp = await notifApi.list(limit)
      list.value = resp.notifications
    } finally {
      loading.value = false
    }
  }

  async function markRead(ids: string[]): Promise<void> {
    await notifApi.markRead(ids)
    list.value = list.value.map(n =>
      ids.includes(n.notificationId) ? { ...n, isRead: true } : n,
    )
  }

  async function markAllRead(): Promise<void> {
    await notifApi.markAllRead()
    list.value = list.value.map(n => ({ ...n, isRead: true }))
  }

  // Called by WebSocket: push a new notification without refetching
  function addNotification(n: Notification): void {
    if (!list.value.find(x => x.notificationId === n.notificationId)) {
      list.value = [n, ...list.value]
    }
  }

  return { list, loading, unreadCount, fetchAll, markRead, markAllRead, addNotification }
})
