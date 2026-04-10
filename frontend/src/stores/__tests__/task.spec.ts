import { describe, it, expect, vi, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { useTaskStore } from '../task'
import type { Task, WsEvent } from '@/api/types'

vi.mock('@/api/client', () => ({
  tasks: {
    list:   vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    delete: vi.fn(),
  },
}))

import * as client from '@/api/client'

const makeTask = (overrides: Partial<Task> = {}): Task => ({
  taskId:      't1',
  workspaceId: 'ws1',
  title:       'Test task',
  status:      'todo',
  priority:    'none',
  createdBy:   'u1',
  createdAt:   1000,
  updatedAt:   1000,
  assignees:   [],
  tags:        [],
  ...overrides,
})

describe('useTaskStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  // ── fetchAll ───────────────────────────────────────────────────────────────

  it('fetchAll populates list and total', async () => {
    const tasks = [makeTask({ taskId: 't1' }), makeTask({ taskId: 't2' })]
    vi.mocked(client.tasks.list).mockResolvedValueOnce({ tasks, total: 2, page: 1, perPage: 50 })

    const store = useTaskStore()
    await store.fetchAll('ws1')

    expect(store.list).toHaveLength(2)
    expect(store.total).toBe(2)
    expect(store.loading).toBe(false)
  })

  it('fetchAll sets error on failure', async () => {
    vi.mocked(client.tasks.list).mockRejectedValueOnce(new Error('Network error'))

    const store = useTaskStore()
    await store.fetchAll('ws1')

    expect(store.error).toBe('Network error')
    expect(store.list).toHaveLength(0)
  })

  // ── create ─────────────────────────────────────────────────────────────────

  it('create prepends task to list', async () => {
    const existing = makeTask({ taskId: 't1' })
    const created  = makeTask({ taskId: 't2', title: 'New task' })
    vi.mocked(client.tasks.create).mockResolvedValueOnce(created)

    const store = useTaskStore()
    store.list  = [existing]

    await store.create('ws1', { title: 'New task', status: 'todo', priority: 'none', assigneeIds: [], tagIds: [] })

    expect(store.list[0]!.taskId).toBe('t2')
    expect(store.list[1]!.taskId).toBe('t1')
  })

  // ── update ─────────────────────────────────────────────────────────────────

  it('update replaces the matching task in list', async () => {
    const original = makeTask({ taskId: 't1', title: 'Old title' })
    const updated  = makeTask({ taskId: 't1', title: 'New title' })
    vi.mocked(client.tasks.update).mockResolvedValueOnce(updated)

    const store = useTaskStore()
    store.list  = [original]

    await store.update('ws1', 't1', { title: 'New title' })

    expect(store.list[0]!.title).toBe('New title')
  })

  // ── remove ─────────────────────────────────────────────────────────────────

  it('remove deletes task from list', async () => {
    vi.mocked(client.tasks.delete).mockResolvedValueOnce({} as never)

    const store = useTaskStore()
    store.list  = [makeTask({ taskId: 't1' }), makeTask({ taskId: 't2' })]

    await store.remove('ws1', 't1')

    expect(store.list).toHaveLength(1)
    expect(store.list[0]!.taskId).toBe('t2')
  })

  // ── applyWsEvent ───────────────────────────────────────────────────────────

  it('applyWsEvent task_created prepends new task', () => {
    const store = useTaskStore()
    store.list  = [makeTask({ taskId: 't1' })]

    const evt: WsEvent = { event: 'task_created', task: makeTask({ taskId: 't2', title: 'WS task' }) }
    store.applyWsEvent(evt)

    expect(store.list[0]!.taskId).toBe('t2')
  })

  it('applyWsEvent task_created ignores duplicate', () => {
    const store = useTaskStore()
    store.list  = [makeTask({ taskId: 't1' })]

    const evt: WsEvent = { event: 'task_created', task: makeTask({ taskId: 't1' }) }
    store.applyWsEvent(evt)

    expect(store.list).toHaveLength(1)
  })

  it('applyWsEvent task_updated replaces task', () => {
    const store = useTaskStore()
    store.list  = [makeTask({ taskId: 't1', title: 'Before' })]

    const evt: WsEvent = { event: 'task_updated', task: makeTask({ taskId: 't1', title: 'After' }) }
    store.applyWsEvent(evt)

    expect(store.list[0]!.title).toBe('After')
  })

  it('applyWsEvent task_deleted removes task', () => {
    const store = useTaskStore()
    store.list  = [makeTask({ taskId: 't1' }), makeTask({ taskId: 't2' })]

    const evt: WsEvent = { event: 'task_deleted', taskId: 't1' }
    store.applyWsEvent(evt)

    expect(store.list).toHaveLength(1)
    expect(store.list[0]!.taskId).toBe('t2')
  })

  it('applyWsEvent unknown event is a no-op', () => {
    const store = useTaskStore()
    store.list  = [makeTask({ taskId: 't1' })]

    const evt: WsEvent = { event: 'unknown' as WsEvent['event'] }
    store.applyWsEvent(evt)

    expect(store.list).toHaveLength(1)
  })
})
