import { test, expect } from '@playwright/test'

const EMAIL = 'alice@example.com'
const TASK = {
  taskId: 't1', workspaceId: 'ws1', title: 'Fix critical bug',
  status: 'in_progress', priority: 'high', dueDate: 1700000000,
  createdBy: 'u1', createdAt: 1000, updatedAt: 1000,
  assignees: [], tags: [],
}

async function stubAuthAndDashboard(page: import('@playwright/test').Page, myTasks: object[] = [TASK]) {
  await page.addInitScript(() => window.localStorage.setItem('tm_rt', 'ref-tok'))
  await page.route('**/auth/refresh', r => r.fulfill({
    status: 200, contentType: 'application/json',
    body: JSON.stringify({ idToken: 'id', accessToken: 'acc', refreshToken: '', expiresIn: 3600 }),
  }))
  await page.route('**/auth/me', r => r.fulfill({
    status: 200, contentType: 'application/json',
    body: JSON.stringify({ userId: 'u1', email: EMAIL, displayName: 'Alice', timezone: 'Asia/Tokyo' }),
  }))
  await page.route('**/dashboard', r => r.fulfill({
    status: 200, contentType: 'application/json',
    body: JSON.stringify({
      stats: { dueTodayCount: 2, workspaceCount: 3, unreadNotifications: 5 },
      myTasks,
    }),
  }))
}

test.describe('Dashboard — stats', () => {
  test.beforeEach(async ({ page }) => { await stubAuthAndDashboard(page) })

  test('shows all three stat cards', async ({ page }) => {
    await page.goto('/')
    await expect(page.locator('text=今日の期限')).toBeVisible()
    await expect(page.locator('text=ワークスペース')).toBeVisible()
    await expect(page.locator('text=未読通知')).toBeVisible()
  })

  test('displays correct stat values', async ({ page }) => {
    await page.goto('/')
    await expect(page.locator('.stat-value.orange')).toHaveText('2')
    await expect(page.locator('.stat-value.blue')).toHaveText('3')
    await expect(page.locator('.stat-value.indigo')).toHaveText('5')
  })
})

test.describe('Dashboard — task list', () => {
  test.beforeEach(async ({ page }) => { await stubAuthAndDashboard(page) })

  test('renders task cards', async ({ page }) => {
    await page.goto('/')
    await expect(page.locator('text=Fix critical bug')).toBeVisible()
  })

  test('shows status label in Japanese', async ({ page }) => {
    await page.goto('/')
    await expect(page.locator('.status-chip')).toHaveText('進行中')
  })

  test('shows priority badge', async ({ page }) => {
    await page.goto('/')
    await expect(page.locator('.priority-badge')).toContainText('high')
  })

  test('shows empty hint when no tasks', async ({ page }) => {
    await stubAuthAndDashboard(page, [])
    await page.goto('/')
    await expect(page.locator('text=割り当てられたタスクはありません')).toBeVisible()
  })
})

test.describe('Dashboard — task card a11y', () => {
  test.beforeEach(async ({ page }) => { await stubAuthAndDashboard(page) })

  test('task card has role="button"', async ({ page }) => {
    await page.goto('/')
    await expect(page.locator('li.task-card').first()).toHaveAttribute('role', 'button')
  })

  test('task card has descriptive aria-label', async ({ page }) => {
    await page.goto('/')
    const label = await page.locator('li.task-card').first().getAttribute('aria-label')
    expect(label).toContain('Fix critical bug')
  })

  test('clicking task card navigates to task detail', async ({ page }) => {
    await page.route('**/workspaces/ws1/tasks/t1', r => r.fulfill({
      status: 200, contentType: 'application/json', body: JSON.stringify(TASK),
    }))
    await page.route('**/workspaces/ws1/members', r => r.fulfill({
      status: 200, contentType: 'application/json', body: JSON.stringify({ members: [] }),
    }))
    await page.route('**/workspaces/ws1/categories', r => r.fulfill({
      status: 200, contentType: 'application/json', body: JSON.stringify({ categories: [] }),
    }))
    await page.route('**/workspaces/ws1/tags', r => r.fulfill({
      status: 200, contentType: 'application/json', body: JSON.stringify({ tags: [] }),
    }))
    await page.route('**/workspaces/ws1/tasks**', r => r.fulfill({
      status: 200, contentType: 'application/json',
      body: JSON.stringify({ tasks: [TASK], total: 1, page: 1, perPage: 50 }),
    }))
    await page.route('**/workspaces/ws1**', r => r.fulfill({
      status: 200, contentType: 'application/json',
      body: JSON.stringify({
        workspaceId: 'ws1', name: 'WS', description: '', createdBy: 'u1',
        role: 'owner', createdAt: 1000, updatedAt: 1000,
      }),
    }))

    await page.goto('/')
    await page.locator('li.task-card').first().click()
    await expect(page).toHaveURL(/workspaces\/ws1\/tasks\/t1/)
  })
})
