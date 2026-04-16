import { test, expect } from '@playwright/test'

const EMAIL = 'alice@example.com'

const WS_OWNER = {
  workspaceId: 'ws1', name: 'Alpha Project', description: 'First workspace',
  createdBy: 'u1', role: 'owner', createdAt: 1000, updatedAt: 1000,
}
const WS_MEMBER = {
  workspaceId: 'ws2', name: 'Beta Team', description: '',
  createdBy: 'u2', role: 'member', createdAt: 1001, updatedAt: 1001,
}

async function stubAuth(page: import('@playwright/test').Page) {
  await page.addInitScript(() => window.localStorage.setItem('tm_rt', 'ref-tok'))
  await page.route('**/auth/refresh', r => r.fulfill({
    status: 200, contentType: 'application/json',
    body: JSON.stringify({ idToken: 'id', accessToken: 'acc', refreshToken: '', expiresIn: 3600 }),
  }))
  await page.route('**/auth/me', r => r.fulfill({
    status: 200, contentType: 'application/json',
    body: JSON.stringify({ userId: 'u1', email: EMAIL, displayName: 'Alice', timezone: 'Asia/Tokyo' }),
  }))
}

async function visitWorkspaces(page: import('@playwright/test').Page, workspaces = [WS_OWNER, WS_MEMBER]) {
  await page.route('**/workspaces', r => {
    if (r.request().resourceType() === 'document') { r.continue(); return }
    r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ workspaces }) })
  })
  await page.goto('/workspaces')
}

test.describe('Workspace list', () => {
  test.beforeEach(async ({ page }) => { await stubAuth(page) })

  test('shows workspace cards', async ({ page }) => {
    await visitWorkspaces(page)
    await expect(page.locator('text=Alpha Project')).toBeVisible()
    await expect(page.locator('text=Beta Team')).toBeVisible()
  })

  test('shows empty state when no workspaces', async ({ page }) => {
    await visitWorkspaces(page, [])
    await expect(page.locator('text=まだワークスペースがありません')).toBeVisible()
  })

  test('owner sees delete button; member does not', async ({ page }) => {
    await visitWorkspaces(page)
    const deleteButtons = page.locator('.btn-danger')
    await expect(deleteButtons).toHaveCount(1)
    await expect(deleteButtons.first()).toHaveAttribute('aria-label', /Alpha Project/)
  })

  test('role badge shows correct role', async ({ page }) => {
    await visitWorkspaces(page)
    await expect(page.locator('.role-badge').first()).toHaveText('owner')
  })
})

test.describe('Workspace creation form', () => {
  test.beforeEach(async ({ page }) => { await stubAuth(page) })

  test('create form is hidden initially', async ({ page }) => {
    await visitWorkspaces(page, [])
    await expect(page.locator('.create-form')).not.toBeVisible()
  })

  test('+ 新規作成 toggles create form', async ({ page }) => {
    await visitWorkspaces(page, [])
    await page.locator('button', { hasText: '+ 新規作成' }).click()
    await expect(page.locator('.create-form')).toBeVisible()
    await page.locator('button', { hasText: '+ 新規作成' }).click()
    await expect(page.locator('.create-form')).not.toBeVisible()
  })

  test('create button is disabled when name is empty', async ({ page }) => {
    await visitWorkspaces(page, [])
    await page.locator('button', { hasText: '+ 新規作成' }).click()
    await expect(page.locator('.form-actions .btn-primary')).toBeDisabled()
  })

  test('create workspace and navigate to it', async ({ page }) => {
    const newWs = {
      workspaceId: 'ws-new', name: 'New WS', description: '',
      createdBy: 'u1', role: 'owner', createdAt: 9999, updatedAt: 9999,
    }
    await page.route('**/workspaces', async (r) => {
      if (r.request().resourceType() === 'document') { await r.continue(); return }
      if (r.request().method() === 'POST') {
        await r.fulfill({ status: 201, contentType: 'application/json', body: JSON.stringify(newWs) })
      } else {
        await r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ workspaces: [] }) })
      }
    })
    await page.route('**/workspaces/ws-new/tasks**', r => r.fulfill({
      status: 200, contentType: 'application/json', body: JSON.stringify({ tasks: [], total: 0, page: 1, perPage: 50 }),
    }))
    await page.route('**/workspaces/ws-new/categories', r => r.fulfill({
      status: 200, contentType: 'application/json', body: JSON.stringify({ categories: [] }),
    }))
    await page.route('**/workspaces/ws-new/tags', r => r.fulfill({
      status: 200, contentType: 'application/json', body: JSON.stringify({ tags: [] }),
    }))
    await page.route('**/workspaces/ws-new/members', r => r.fulfill({
      status: 200, contentType: 'application/json', body: JSON.stringify({ members: [] }),
    }))
    await page.route('**/workspaces/ws-new**', r => r.fulfill({
      status: 200, contentType: 'application/json', body: JSON.stringify(newWs),
    }))

    await page.goto('/workspaces')
    await page.locator('button', { hasText: '+ 新規作成' }).click()
    await page.fill('#ws-name', 'New WS')
    await page.locator('.form-actions .btn-primary').click()

    await expect(page).toHaveURL(/workspaces\/ws-new/)
  })

  test('shows error message when creation fails', async ({ page }) => {
    await page.route('**/workspaces', async (r) => {
      if (r.request().resourceType() === 'document') { await r.continue(); return }
      if (r.request().method() === 'POST') {
        await r.fulfill({ status: 500, contentType: 'application/json', body: JSON.stringify({ error: 'Server error' }) })
      } else {
        await r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ workspaces: [] }) })
      }
    })

    await page.goto('/workspaces')
    await page.locator('button', { hasText: '+ 新規作成' }).click()
    await page.fill('#ws-name', 'Fail WS')
    await page.locator('.form-actions .btn-primary').click()

    await expect(page.locator('.error-msg')).toBeVisible()
  })

  test('cancel button hides the form', async ({ page }) => {
    await visitWorkspaces(page, [])
    await page.locator('button', { hasText: '+ 新規作成' }).click()
    await page.locator('.form-actions button', { hasText: 'キャンセル' }).click()
    await expect(page.locator('.create-form')).not.toBeVisible()
  })
})
