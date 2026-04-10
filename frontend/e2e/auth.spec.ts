import { test, expect } from '@playwright/test'

/**
 * E2E: Authentication flows
 * All API calls are intercepted via route().fulfill() so no backend is needed.
 */

const EMAIL    = 'alice@example.com'
const PASSWORD = 'Password1!'

async function stubSession(page: import('@playwright/test').Page) {
  // Plant refresh token
  await page.addInitScript(() => {
    window.localStorage.setItem('tm_rt', 'ref-tok')
  })
  await page.route('**/auth/refresh', r => r.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ idToken: 'id', accessToken: 'acc', refreshToken: '', expiresIn: 3600 }),
  }))
  await page.route('**/auth/me', r => r.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ userId: 'u1', email: EMAIL, displayName: 'Alice', timezone: 'Asia/Tokyo' }),
  }))
  await page.route('**/dashboard', r => r.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({
      stats: { dueTodayCount: 0, workspaceCount: 0, unreadNotifications: 0 },
      myTasks: [],
    }),
  }))
}

test.describe('Login page', () => {
  test('renders login form elements', async ({ page }) => {
    await page.goto('/login')
    await expect(page.locator('input[type="email"]')).toBeVisible()
    await expect(page.locator('input[type="password"]')).toBeVisible()
    await expect(page.locator('button[type="submit"]')).toBeVisible()
  })

  test('shows error on invalid credentials', async ({ page }) => {
    await page.route('**/auth/login', r => r.fulfill({
      status: 401,
      contentType: 'application/json',
      body: JSON.stringify({ error: 'Invalid email or password' }),
    }))

    await page.goto('/login')
    await page.fill('input[type="email"]', EMAIL)
    await page.fill('input[type="password"]', 'wrong')
    await page.click('button[type="submit"]')
    await expect(page.locator('text=Invalid email or password')).toBeVisible()
  })

  test('navigates to dashboard on successful login', async ({ page }) => {
    await page.route('**/auth/login', r => r.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        idToken: 'id', accessToken: 'acc', refreshToken: 'ref', expiresIn: 3600,
        user: { userId: 'u1', email: EMAIL, displayName: 'Alice' },
      }),
    }))
    await page.route('**/auth/me', r => r.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ userId: 'u1', email: EMAIL, displayName: 'Alice', timezone: 'Asia/Tokyo' }),
    }))
    await page.route('**/dashboard', r => r.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ stats: { dueTodayCount: 0, workspaceCount: 0, unreadNotifications: 0 }, myTasks: [] }),
    }))

    await page.goto('/login')
    await page.fill('input[type="email"]', EMAIL)
    await page.fill('input[type="password"]', PASSWORD)
    await page.click('button[type="submit"]')
    await expect(page).not.toHaveURL(/login/)
  })
})

test.describe('Auth guard', () => {
  test('redirects unauthenticated user from / to /login', async ({ page }) => {
    // No tm_rt in storage
    await page.goto('/')
    await expect(page).toHaveURL(/login/)
  })

  test('authenticated user visiting /login is redirected to dashboard', async ({ page }) => {
    await stubSession(page)
    await page.goto('/login')
    await expect(page).not.toHaveURL(/login/)
  })
})

test.describe('Signup page', () => {
  test('renders email and password fields', async ({ page }) => {
    await page.goto('/signup')
    await expect(page.locator('input[type="email"]')).toBeVisible()
    await expect(page.locator('input[type="password"]').first()).toBeVisible()
  })
})

test.describe('Forgot password page', () => {
  test('renders email field', async ({ page }) => {
    await page.goto('/forgot-password')
    await expect(page.locator('input[type="email"]')).toBeVisible()
  })
})
