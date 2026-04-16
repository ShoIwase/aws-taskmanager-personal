import { test, expect } from '@playwright/test'

const EMAIL = 'alice@example.com'

const UNREAD = {
  notificationId: 'n1', userId: 'u1', type: 'task_assigned',
  title: 'New task assigned', body: 'You were assigned to "Fix bug"',
  metadata: {}, isRead: false, createdAt: 1700000000,
}
const READ = {
  notificationId: 'n2', userId: 'u1', type: 'task_updated',
  title: 'Task updated', body: 'Task status changed',
  metadata: {}, isRead: true, createdAt: 1699999000,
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

async function visitNotifications(page: import('@playwright/test').Page, notifications: object[]) {
  await page.route('**/notifications**', r => {
    if (r.request().resourceType() === 'document') { r.continue(); return }
    r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ notifications }) })
  })
  await page.goto('/notifications')
}

test.describe('Notifications — empty state', () => {
  test.beforeEach(async ({ page }) => { await stubAuth(page) })

  test('shows empty hint when no notifications', async ({ page }) => {
    await visitNotifications(page, [])
    await expect(page.locator('text=通知はありません')).toBeVisible()
  })

  test('mark-all button is absent when list is empty', async ({ page }) => {
    await visitNotifications(page, [])
    await expect(page.locator('text=すべて既読にする')).not.toBeVisible()
  })
})

test.describe('Notifications — list rendering', () => {
  test.beforeEach(async ({ page }) => { await stubAuth(page) })

  test('renders notification titles', async ({ page }) => {
    await visitNotifications(page, [UNREAD, READ])
    await expect(page.locator('text=New task assigned')).toBeVisible()
    await expect(page.locator('text=Task updated')).toBeVisible()
  })

  test('unread item has unread class', async ({ page }) => {
    await visitNotifications(page, [UNREAD])
    await expect(page.locator('li.notif-item.unread')).toHaveCount(1)
  })

  test('unread dot is visible for unread item', async ({ page }) => {
    await visitNotifications(page, [UNREAD])
    await expect(page.locator('.unread-dot')).toBeVisible()
  })

  test('read item has no unread-dot', async ({ page }) => {
    await visitNotifications(page, [READ])
    await expect(page.locator('.unread-dot')).not.toBeVisible()
  })
})

test.describe('Notifications — mark-all button', () => {
  test.beforeEach(async ({ page }) => { await stubAuth(page) })

  test('mark-all button visible when unread items exist', async ({ page }) => {
    await visitNotifications(page, [UNREAD])
    await expect(page.locator('text=すべて既読にする')).toBeVisible()
  })

  test('mark-all button absent when all items are read', async ({ page }) => {
    await visitNotifications(page, [READ])
    await expect(page.locator('text=すべて既読にする')).not.toBeVisible()
  })

  test('clicking mark-all calls the API and removes button', async ({ page }) => {
    await page.route('**/notifications/read-all', r => r.fulfill({
      status: 200, contentType: 'application/json', body: JSON.stringify({ updated: 1 }),
    }))
    await visitNotifications(page, [UNREAD])
    await page.locator('text=すべて既読にする').click()
    await expect(page.locator('text=すべて既読にする')).not.toBeVisible()
  })
})

test.describe('Notifications — mark single read', () => {
  test.beforeEach(async ({ page }) => { await stubAuth(page) })

  test('clicking unread item marks it as read', async ({ page }) => {
    await page.route('**/notifications/read', r => r.fulfill({
      status: 200, contentType: 'application/json', body: JSON.stringify({ updated: 1 }),
    }))
    await visitNotifications(page, [UNREAD])
    await page.locator('li.notif-item.unread').first().click()
    await expect(page.locator('li.notif-item.unread')).toHaveCount(0)
  })
})

test.describe('Notifications — a11y', () => {
  test.beforeEach(async ({ page }) => { await stubAuth(page) })

  test('unread item has role="button" and tabindex="0"', async ({ page }) => {
    await visitNotifications(page, [UNREAD])
    const li = page.locator('li.notif-item').first()
    await expect(li).toHaveAttribute('role', 'button')
    await expect(li).toHaveAttribute('tabindex', '0')
  })

  test('read item has no role="button"', async ({ page }) => {
    await visitNotifications(page, [READ])
    const li = page.locator('li.notif-item').first()
    await expect(li).not.toHaveAttribute('role')
  })
})
