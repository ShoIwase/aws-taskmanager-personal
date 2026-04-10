import { describe, it, expect, vi, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useNotificationStore } from '../notification'
import type { Notification } from '@/api/types'

vi.mock('@/api/client', () => ({
  notifications: {
    list:       vi.fn(),
    markRead:   vi.fn(),
    markAllRead: vi.fn(),
  },
}))

import * as client from '@/api/client'

const makeNotif = (overrides: Partial<Notification> = {}): Notification => ({
  notificationId: 'n1',
  userId:         'u1',
  type:           'task_assigned',
  title:          'Test',
  body:           'Body',
  metadata:       {},
  isRead:         false,
  createdAt:      1000,
  ...overrides,
})

describe('useNotificationStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  // ── unreadCount ────────────────────────────────────────────────────────────

  it('unreadCount reflects unread items', () => {
    const store = useNotificationStore()
    store.list  = [
      makeNotif({ notificationId: 'n1', isRead: false }),
      makeNotif({ notificationId: 'n2', isRead: true }),
      makeNotif({ notificationId: 'n3', isRead: false }),
    ]
    expect(store.unreadCount).toBe(2)
  })

  it('unreadCount is 0 when all read', () => {
    const store = useNotificationStore()
    store.list  = [makeNotif({ isRead: true })]
    expect(store.unreadCount).toBe(0)
  })

  it('unreadCount is 0 on empty list', () => {
    const store = useNotificationStore()
    expect(store.unreadCount).toBe(0)
  })

  // ── fetchAll ────────────────────────────────────────────────────────────────

  it('fetchAll populates list', async () => {
    const notifs = [makeNotif({ notificationId: 'n1' }), makeNotif({ notificationId: 'n2' })]
    vi.mocked(client.notifications.list).mockResolvedValueOnce({ notifications: notifs })

    const store = useNotificationStore()
    await store.fetchAll()

    expect(store.list).toHaveLength(2)
    expect(store.loading).toBe(false)
  })

  it('fetchAll passes limit parameter', async () => {
    vi.mocked(client.notifications.list).mockResolvedValueOnce({ notifications: [] })

    const store = useNotificationStore()
    await store.fetchAll(20)

    expect(client.notifications.list).toHaveBeenCalledWith(20)
  })

  // ── markRead ────────────────────────────────────────────────────────────────

  it('markRead sets isRead=true for matching ids', async () => {
    vi.mocked(client.notifications.markRead).mockResolvedValueOnce({} as never)

    const store = useNotificationStore()
    store.list  = [
      makeNotif({ notificationId: 'n1', isRead: false }),
      makeNotif({ notificationId: 'n2', isRead: false }),
    ]
    await store.markRead(['n1'])

    expect(store.list.find(n => n.notificationId === 'n1')?.isRead).toBe(true)
    expect(store.list.find(n => n.notificationId === 'n2')?.isRead).toBe(false)
  })

  it('markRead does not touch unrelated items', async () => {
    vi.mocked(client.notifications.markRead).mockResolvedValueOnce({} as never)

    const store = useNotificationStore()
    store.list  = [makeNotif({ notificationId: 'n1', isRead: false })]
    await store.markRead(['n99'])

    expect(store.list[0]!.isRead).toBe(false)
  })

  // ── markAllRead ─────────────────────────────────────────────────────────────

  it('markAllRead marks every item as read', async () => {
    vi.mocked(client.notifications.markAllRead).mockResolvedValueOnce({} as never)

    const store = useNotificationStore()
    store.list  = [
      makeNotif({ notificationId: 'n1', isRead: false }),
      makeNotif({ notificationId: 'n2', isRead: false }),
    ]
    await store.markAllRead()

    expect(store.list.every(n => n.isRead)).toBe(true)
    expect(store.unreadCount).toBe(0)
  })

  // ── addNotification ─────────────────────────────────────────────────────────

  it('addNotification prepends new notification', () => {
    const store = useNotificationStore()
    store.list  = [makeNotif({ notificationId: 'n1' })]

    store.addNotification(makeNotif({ notificationId: 'n2', title: 'New!' }))

    expect(store.list[0]!.notificationId).toBe('n2')
    expect(store.list).toHaveLength(2)
  })

  it('addNotification ignores duplicates', () => {
    const store = useNotificationStore()
    store.list  = [makeNotif({ notificationId: 'n1' })]

    store.addNotification(makeNotif({ notificationId: 'n1' }))

    expect(store.list).toHaveLength(1)
  })
})
