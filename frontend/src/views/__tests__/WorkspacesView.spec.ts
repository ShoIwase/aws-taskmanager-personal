import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import { createRouter, createMemoryHistory } from 'vue-router'
import WorkspacesView from '../WorkspacesView.vue'
import { useWorkspaceStore } from '@/stores/workspace'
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
    global: { plugins: [createPinia(), router] },
  })
}

describe('WorkspacesView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('shows empty state when no workspaces', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces: [] })
    const wrapper = mountView()
    await flushPromises()
    expect(wrapper.text()).toContain('まだワークスペースがありません')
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
  })

  it('shows delete button only for owner', async () => {
    const workspaces = [
      makeWs({ workspaceId: 'ws1', name: 'Alpha', role: 'owner' }),
      makeWs({ workspaceId: 'ws2', name: 'Beta',  role: 'member' }),
    ]
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces })
    const wrapper = mountView()
    await flushPromises()

    const deleteButtons = wrapper.findAll('button.btn-danger')
    expect(deleteButtons).toHaveLength(1)
    expect(deleteButtons[0]!.attributes('aria-label')).toContain('Alpha')
  })

  it('create form is hidden initially', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces: [] })
    const wrapper = mountView()
    await flushPromises()
    expect(wrapper.find('.create-form').exists()).toBe(false)
  })

  it('+ 新規作成 toggles create form', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces: [] })
    const wrapper = mountView()
    await flushPromises()

    const createBtn = wrapper.find('button.btn-primary')
    await createBtn.trigger('click')
    expect(wrapper.find('.create-form').exists()).toBe(true)

    await createBtn.trigger('click')
    expect(wrapper.find('.create-form').exists()).toBe(false)
  })

  it('create button is disabled when name is empty', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces: [] })
    const wrapper = mountView()
    await flushPromises()

    // Open form
    await wrapper.find('button.btn-primary').trigger('click')

    const submitBtn = wrapper.find('.form-actions .btn-primary')
    expect(submitBtn.attributes('disabled')).toBeDefined()
  })

  it('form submission calls wsStore.create', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces: [] })
    vi.mocked(client.workspaces.create).mockResolvedValueOnce(
      makeWs({ workspaceId: 'ws-new', name: 'New WS' }),
    )

    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('button.btn-primary').trigger('click')
    await wrapper.find('#ws-name').setValue('New WS')
    await wrapper.find('.form-actions .btn-primary').trigger('click')
    await flushPromises()

    expect(client.workspaces.create).toHaveBeenCalledWith({ name: 'New WS', description: '' })
  })

  it('create form shows error on failure', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces: [] })
    vi.mocked(client.workspaces.create).mockRejectedValueOnce(new Error('Server error'))

    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('button.btn-primary').trigger('click')
    await wrapper.find('#ws-name').setValue('Fail WS')
    await wrapper.find('.form-actions .btn-primary').trigger('click')
    await flushPromises()

    expect(wrapper.find('.error-msg').exists()).toBe(true)
    expect(wrapper.find('.error-msg').text()).toContain('Server error')
  })

  it('form name input has correct accessibility attributes', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({ workspaces: [] })
    const wrapper = mountView()
    await flushPromises()

    await wrapper.find('button.btn-primary').trigger('click')

    const nameInput = wrapper.find('#ws-name')
    expect(nameInput.exists()).toBe(true)
    // label for should match
    const label = wrapper.find('label[for="ws-name"]')
    expect(label.exists()).toBe(true)
  })

  it('role badge is displayed per workspace', async () => {
    vi.mocked(client.workspaces.list).mockResolvedValueOnce({
      workspaces: [makeWs({ role: 'admin' })],
    })
    const wrapper = mountView()
    await flushPromises()
    expect(wrapper.find('.role-badge').text()).toBe('admin')
  })
})
