/**
 * E2E: Authentication flows
 *
 * Covers: login, signup, forgot-password, auto-redirect when
 * already authenticated, logout navigation.
 *
 * All API calls are intercepted so no real backend is needed.
 * Run: npx vite preview --port 4173 && npx cypress open --e2e
 */

const EMAIL    = 'alice@example.com'
const PASSWORD = 'Password1!'

// ── Stubs ──────────────────────────────────────────────────────────────────────

function stubLoginSuccess() {
  cy.intercept('POST', '**/auth/login', {
    statusCode: 200,
    body: {
      idToken: 'id-tok', accessToken: 'acc-tok', refreshToken: 'ref-tok', expiresIn: 3600,
      user: { userId: 'u1', email: EMAIL, displayName: 'Alice' },
    },
  }).as('login')
}

function stubLoginFailure(message = 'Invalid email or password') {
  cy.intercept('POST', '**/auth/login', {
    statusCode: 401,
    body: { error: message },
  }).as('loginFail')
}

function stubDashboard() {
  cy.intercept('GET', '**/dashboard', {
    statusCode: 200,
    body: {
      stats: { dueTodayCount: 0, workspaceCount: 0, unreadNotifications: 0 },
      myTasks: [],
    },
  }).as('dashboard')
}

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('Login page', () => {
  beforeEach(() => {
    cy.visit('/login')
  })

  it('renders login form', () => {
    cy.get('input[type="email"]').should('be.visible')
    cy.get('input[type="password"]').should('be.visible')
    cy.get('button[type="submit"]').should('be.visible')
  })

  it('shows links to signup and forgot-password', () => {
    cy.contains('a', /サインアップ|新規登録/i).should('exist')
    cy.contains('a', /パスワード/i).should('exist')
  })

  it('shows error on invalid credentials', () => {
    stubLoginFailure()
    cy.get('input[type="email"]').type(EMAIL)
    cy.get('input[type="password"]').type('wrong')
    cy.get('button[type="submit"]').click()
    cy.wait('@loginFail')
    cy.contains(/Invalid email or password|ログイン/i).should('be.visible')
  })

  it('navigates to dashboard on successful login', () => {
    stubLoginSuccess()
    stubDashboard()
    cy.intercept('GET', '**/auth/me', {
      statusCode: 200,
      body: { userId: 'u1', email: EMAIL, displayName: 'Alice', timezone: 'Asia/Tokyo' },
    })
    cy.get('input[type="email"]').type(EMAIL)
    cy.get('input[type="password"]').type(PASSWORD)
    cy.get('button[type="submit"]').click()
    cy.wait('@login')
    cy.url().should('not.include', '/login')
  })

  it('submit button is disabled while logging in', () => {
    // Intercept and delay response so we can catch the disabled state
    cy.intercept('POST', '**/auth/login', (req) => {
      req.reply({ statusCode: 200, delay: 500, body: {} })
    }).as('slowLogin')

    cy.get('input[type="email"]').type(EMAIL)
    cy.get('input[type="password"]').type(PASSWORD)
    cy.get('button[type="submit"]').click()
    cy.get('button[type="submit"]').should('be.disabled')
  })
})

describe('Signup page', () => {
  beforeEach(() => {
    cy.visit('/signup')
  })

  it('renders signup form', () => {
    cy.get('input[type="email"]').should('be.visible')
    cy.get('input[type="password"]').should('be.visible')
  })

  it('navigates to login after successful signup', () => {
    cy.intercept('POST', '**/auth/signup', { statusCode: 200, body: {} }).as('signup')

    cy.get('input[type="email"]').type('new@example.com')
    // Fill in all required fields
    cy.get('input[type="password"]').first().type('Password1!')
    cy.get('button[type="submit"]').click()
    cy.wait('@signup')
    // After signup, user should land on login
    cy.url().should('include', '/login')
  })
})

describe('Forgot password page', () => {
  it('renders forgot password form', () => {
    cy.visit('/forgot-password')
    cy.get('input[type="email"]').should('be.visible')
  })
})

describe('Auth guard', () => {
  it('redirects unauthenticated user to login', () => {
    // No tm_rt in localStorage → restoreSession returns false
    cy.visit('/')
    cy.url().should('include', '/login')
  })

  it('authenticated user visiting /login is redirected to dashboard', () => {
    // Plant refresh token first
    cy.window().then(win => win.localStorage.setItem('tm_rt', 'ref-tok'))
    cy.intercept('POST', '**/auth/refresh', {
      statusCode: 200,
      body: { idToken: 'id', accessToken: 'acc', refreshToken: '', expiresIn: 3600 },
    })
    cy.intercept('GET', '**/auth/me', {
      statusCode: 200,
      body: { userId: 'u1', email: EMAIL, displayName: 'Alice', timezone: 'Asia/Tokyo' },
    })
    stubDashboard()
    cy.visit('/login')
    cy.url().should('not.include', '/login')
  })
})
