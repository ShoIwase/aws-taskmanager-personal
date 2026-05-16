import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import { createRouter, createMemoryHistory } from 'vue-router'
import TaskDetailView from '../TaskDetailView.vue'
import type { Task, Comment } from '@/api/types'

// ── Stable mock instances (shared across all calls) ───────────────────────────

const mockTaskStore = {
  update: vi.fn(),
  remove: vi.fn(),
  create: vi.fn(),
}

// ── Mocks ────────────────────────────────────────────────────────────────────

vi.mock('@/api/client', () => ({
  tasks:    { get: vi.fn(), update: vi.fn(), delete: vi.fn() },
  comments: { list: vi.fn(), create: vi.fn(), update: vi.fn(), delete: vi.fn() },
  members:    { list: vi.fn() },
  categories: { list: vi.fn() },
  tags:       { list: vi.fn() },
}))

vi.mock('@/stores/task', () => ({
  useTaskStore: () => mockTaskStore,
}))

vi.mock('@/stores/workspace', () => ({
  useWorkspaceStore: () => ({
    fetchMembers:    vi.fn(),
    fetchCategories: vi.fn(),
    fetchTags:       vi.fn(),
    catList:         [],
    members:         [],
    tagList:         [],
  }),
}))

import * as client from '@/api/client'

// ── Helpers ───────────────────────────────────────────────────────────────────

const REMINDER_TS = 1800000000  // 2027-01-15T06:40:00Z

const makeTask = (overrides: Partial<Task> = {}): Task => ({
  workspaceId: 'ws-1',
  taskId:      'task-1',
  title:       'Test Task',
  status:      'todo',
  priority:    'medium',
  createdBy:   'user-owner',
  createdAt:   1000,
  updatedAt:   1000,
  assignees:   [],
  tags:        [],
  subtasks:    [],
  ...overrides,
})

const router = createRouter({
  history: createMemoryHistory(),
  routes: [
    { path: '/workspaces/:wsId/tasks/:taskId', component: TaskDetailView },
    { path: '/workspaces/:wsId',               component: { template: '<div />' } },
  ],
})

async function mountView(task: Task) {
  vi.mocked(client.tasks.get).mockResolvedValue(task)
  vi.mocked(client.comments.list).mockResolvedValue({ comments: [] as Comment[] })

  await router.push(`/workspaces/ws-1/tasks/task-1`)
  await router.isReady()

  const wrapper = mount(TaskDetailView, {
    attachTo: document.body,
    global: { plugins: [createPinia(), router] },
  })
  await flushPromises()
  return wrapper
}

async function openEditModal(wrapper: ReturnType<typeof mount>) {
  const editBtn = wrapper.find('button.btn-ghost.sm')
  await editBtn.trigger('click')
  await flushPromises()
}

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('TaskDetailView — reminderAt', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    // clearAllMocks resets call history but keeps the mock reference intact
    mockTaskStore.update.mockReset()
    mockTaskStore.remove.mockReset()
    mockTaskStore.create.mockReset()
  })

  afterEach(() => {
    document.querySelectorAll('.modal-backdrop').forEach(el => el.remove())
  })

  it('shows reminderAt in sidebar when set', async () => {
    const wrapper = await mountView(makeTask({ reminderAt: REMINDER_TS }))
    expect(wrapper.text()).toContain('リマインダー')
    wrapper.unmount()
  })

  it('does not show reminderAt in sidebar when not set', async () => {
    const wrapper = await mountView(makeTask())
    // サイドバーにリマインダー行が出ないことを確認
    const sidebarLabels = wrapper.findAll('.sidebar-label')
    const labels = sidebarLabels.map(el => el.text())
    expect(labels).not.toContain('リマインダー')
    wrapper.unmount()
  })

  it('edit modal pre-fills reminderAt from task', async () => {
    const wrapper = await mountView(makeTask({ reminderAt: REMINDER_TS }))
    await openEditModal(wrapper)

    const input = document.querySelector<HTMLInputElement>('input[type="datetime-local"]')
    expect(input).not.toBeNull()
    // datetime-local format: "YYYY-MM-DDTHH:MM"
    expect(input!.value).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/)
    wrapper.unmount()
  })

  it('edit modal shows empty reminderAt when task has no reminder', async () => {
    const wrapper = await mountView(makeTask())
    await openEditModal(wrapper)

    const input = document.querySelector<HTMLInputElement>('input[type="datetime-local"]')
    expect(input).not.toBeNull()
    expect(input!.value).toBe('')
    wrapper.unmount()
  })

  it('saveEdit sends reminderAt as unix timestamp', async () => {
    mockTaskStore.update.mockResolvedValue(makeTask({ reminderAt: REMINDER_TS }))

    const wrapper = await mountView(makeTask())
    await openEditModal(wrapper)

    const input = document.querySelector<HTMLInputElement>('input[type="datetime-local"]')
    input!.value = '2027-01-15T06:40'
    input!.dispatchEvent(new Event('input'))
    await flushPromises()

    const saveBtn = document.querySelector<HTMLButtonElement>('.modal-footer .btn-primary')
    saveBtn!.click()
    await flushPromises()

    expect(mockTaskStore.update).toHaveBeenCalledWith(
      'ws-1',
      'task-1',
      expect.objectContaining({ reminderAt: expect.any(Number) }),
    )
    const call = mockTaskStore.update.mock.calls[0]![2] as { reminderAt: number }
    expect(call.reminderAt).toBeGreaterThan(0)
    wrapper.unmount()
  })

  it('saveEdit sends reminderAt: null when field is cleared', async () => {
    mockTaskStore.update.mockResolvedValue(makeTask())

    const wrapper = await mountView(makeTask({ reminderAt: REMINDER_TS }))
    await openEditModal(wrapper)

    const input = document.querySelector<HTMLInputElement>('input[type="datetime-local"]')
    input!.value = ''
    input!.dispatchEvent(new Event('input'))
    await flushPromises()

    const saveBtn = document.querySelector<HTMLButtonElement>('.modal-footer .btn-primary')
    saveBtn!.click()
    await flushPromises()

    expect(mockTaskStore.update).toHaveBeenCalledWith(
      'ws-1',
      'task-1',
      expect.objectContaining({ reminderAt: null }),
    )
    wrapper.unmount()
  })
})
