import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import { createRouter, createMemoryHistory } from 'vue-router'
import WorkspacesView from '../WorkspacesView.vue'
import type { Workspace } from '@/api/types'

vi.mock('@/api/client', () => ({
  workspaces: {
    list:   vi.fn(),
    create: vi.fn(),
    get:    vi.fn(),
    update: vi.fn(),
    delete: vi.fn(),
  },
  members:    { list: vi.fn(), invite: vi.fn(), updateRole: vi.fn(), remove: vi.fn() },
  categories: { list: vi.fn(), create: vi.fn(), update: vi.fn(), delete: vi.fn() },
  tags:       { list: vi.fn(), create: vi.fn(), update: vi.fn(), delete: vi.fn() },
}))

import * as client from '@/api/client'

const router = createRouter({
  history: createMemoryHistory(),
  routes: [
    { path: '/',                          component: { template: '<div />' } },
    { path: '/workspaces',                component: { template: '<div />' } },
    { path: '/workspaces/:wsId',          component: { template: '<div />' } },
    { path: '/workspaces/:wsId/members',  component: { template: '<div />' } },
    { path: '/workspaces/:wsId/settings', component: { template: '<div />' } },
  ],
})

const makeWs = (overrides: Partial<Workspace> = {}): Workspace => ({
  workspaceId: 'ws1',
  name:        'My Workspace',
  description: 'A description',
  createdBy:   'u1',
  role:        'owner',
  createdAt:   1000,
  updatedAt:   1000,
  ...overrides,
})

function mountView() {
  return mount(WorkspacesView, {
    attachTo: document.body,
    global: { plugins: [createPinia(), router] },
  })
}

describe('WorkspacesView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  afterEach(() => {
    // Clean up Teleport content from document.body
    document.querySelectorAll('.modal-backdrop').forEach(el => el.remove())
  })

  it('shows empty state when no workspaces', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces: [] })
    const wrapper = mountView()
    await flushPromises()
    expect(wrapper.text()).toContain('ワークスペースがありません')
    wrapper.unmount()
  })

  it('renders workspace cards', async () => {
    const workspaces = [
      makeWs({ workspaceId: 'ws1', name: 'Alpha' }),
      makeWs({ workspaceId: 'ws2', name: 'Beta', role: 'member' }),
    ]
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces })
    const wrapper = mountView()
    await flushPromises()
    expect(wrapper.text()).toContain('Alpha')
    expect(wrapper.text()).toContain('Beta')
    wrapper.unmount()
  })

  it('shows delete button only for owner', async () => {
    const workspaces = [
      makeWs({ workspaceId: 'ws1', name: 'Alpha', role: 'owner' }),
      makeWs({ workspaceId: 'ws2', name: 'Beta',  role: 'member' }),
    ]
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces })
    const wrapper = mountView()
    await flushPromises()

    // Delete button: class="action-link danger" and aria-label contains workspace name
    const deleteButtons = wrapper.findAll('.action-link.danger')
    expect(deleteButtons).toHaveLength(1)
    expect(deleteButtons[0]!.attributes('aria-label')).toContain('Alpha')
    wrapper.unmount()
  })

  it('create modal is hidden initially', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces: [] })
    const wrapper = mountView()
    await flushPromises()
    expect(document.querySelector('.modal')).toBeNull()
    wrapper.unmount()
  })

  it('+ 新規作成 opens modal', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces: [] })
    const wrapper = mountView()
    await flushPromises()

    const createBtn = wrapper.find('button.btn-primary')
    await createBtn.trigger('click')
    await flushPromises()

    expect(document.querySelector('.modal')).not.toBeNull()
    wrapper.unmount()
  })

  it('create button is disabled when name is empty', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces: [] })
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('button.btn-primary').trigger('click')
    await flushPromises()

    const submitBtn = document.querySelector<HTMLButtonElement>('.modal-footer .btn-primary')
    expect(submitBtn?.disabled).toBe(true)
    wrapper.unmount()
  })

  it('form submission calls wsStore.create', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces: [] })
    vi.mocked(client.workspaces.create).mockResolvedValueOnce(
      makeWs({ workspaceId: 'ws-new', name: 'New WS' }),
    )

    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('button.btn-primary').trigger('click')
    await flushPromises()

    const nameInput = document.querySelector<HTMLInputElement>('#ws-name')
    expect(nameInput).not.toBeNull()
    nameInput!.value = 'New WS'
    nameInput!.dispatchEvent(new Event('input'))
    await flushPromises()

    const submitBtn = document.querySelector<HTMLButtonElement>('.modal-footer .btn-primary')
    submitBtn!.click()
    await flushPromises()

    expect(client.workspaces.create).toHaveBeenCalledWith({ name: 'New WS', description: '' })
    wrapper.unmount()
  })

  it('create form shows error on failure', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces: [] })
    vi.mocked(client.workspaces.create).mockRejectedValueOnce(new Error('Server error'))

    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('button.btn-primary').trigger('click')
    await flushPromises()

    const nameInput = document.querySelector<HTMLInputElement>('#ws-name')
    nameInput!.value = 'Fail WS'
    nameInput!.dispatchEvent(new Event('input'))
    await flushPromises()

    document.querySelector<HTMLButtonElement>('.modal-footer .btn-primary')!.click()
    await flushPromises()

    const errorBox = document.querySelector('.error-box')
    expect(errorBox).not.toBeNull()
    expect(errorBox!.textContent).toContain('Server error')
    wrapper.unmount()
  })

  it('form name input has label', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces: [] })
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('button.btn-primary').trigger('click')
    await flushPromises()

    expect(document.querySelector('#ws-name')).not.toBeNull()
    expect(document.querySelector('label[for="ws-name"]')).not.toBeNull()
    wrapper.unmount()
  })

  it('role chip is displayed per workspace', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({
      workspaces: [makeWs({ role: 'admin' })],
    })
    const wrapper = mountView()
    await flushPromises()
    expect(wrapper.find('.role-chip').text()).toBe('管理者')
    wrapper.unmount()
  })
})
