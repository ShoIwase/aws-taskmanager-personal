/**
 * E2E: Dashboard
 *
 * Covers: stats display, my-tasks list, task card click navigation,
 * keyboard accessibility, empty state.
 */

function stubAuth() {
  cy.window().then(win => win.localStorage.setItem('tm_rt', 'ref-tok'))
  cy.intercept('POST', '**/auth/refresh', {
    statusCode: 200,
    body: { idToken: 'id', accessToken: 'acc', refreshToken: '', expiresIn: 3600 },
  })
  cy.intercept('GET', '**/auth/me', {
    statusCode: 200,
    body: { userId: 'u1', email: 'alice@example.com', displayName: 'Alice', timezone: 'Asia/Tokyo' },
  })
}

const TASK = {
  taskId: 't1', workspaceId: 'ws1', title: 'Fix critical bug',
  status: 'in_progress', priority: 'high', dueDate: 1700000000,
  assignees: [], tags: [], createdAt: 1000, updatedAt: 1000,
}

function visitDashboard(overrides: object = {}) {
  cy.intercept('GET', '**/dashboard', {
    statusCode: 200,
    body: {
      stats: { dueTodayCount: 2, workspaceCount: 3, unreadNotifications: 5 },
      myTasks: [TASK],
      ...overrides,
    },
  }).as('dashboard')
  cy.visit('/')
  cy.wait('@dashboard')
}

describe('Dashboard — stats', () => {
  beforeEach(stubAuth)

  it('displays all three stat cards', () => {
    visitDashboard()
    cy.contains('今日の期限').should('be.visible')
    cy.contains('ワークスペース').should('be.visible')
    cy.contains('未読通知').should('be.visible')
  })

  it('shows correct stat values', () => {
    visitDashboard()
    cy.get('.stat-value.orange').should('have.text', '2')
    cy.get('.stat-value.blue').should('have.text', '3')
    cy.get('.stat-value.indigo').should('have.text', '5')
  })
})

describe('Dashboard — task list', () => {
  beforeEach(stubAuth)

  it('renders task cards', () => {
    visitDashboard()
    cy.contains('Fix critical bug').should('be.visible')
  })

  it('shows status label in Japanese', () => {
    visitDashboard()
    cy.get('.status-chip').should('have.text', '進行中')
  })

  it('shows priority badge', () => {
    visitDashboard()
    cy.get('.priority-badge').should('contain.text', 'high')
  })

  it('shows due date', () => {
    visitDashboard()
    cy.get('.due').should('be.visible')
  })

  it('shows empty hint when no tasks', () => {
    visitDashboard({ myTasks: [] })
    cy.contains('割り当てられたタスクはありません').should('be.visible')
  })
})

describe('Dashboard — task card accessibility', () => {
  beforeEach(stubAuth)

  it('task card has role="button" and tabindex', () => {
    visitDashboard()
    cy.get('li.task-card')
      .should('have.attr', 'role', 'button')
      .and('have.attr', 'tabindex', '0')
  })

  it('task card has descriptive aria-label', () => {
    visitDashboard()
    cy.get('li.task-card')
      .should('have.attr', 'aria-label')
      .and('include', 'Fix critical bug')
  })

  it('clicking task card navigates to task detail', () => {
    cy.intercept('GET', '**/workspaces/ws1/tasks/t1', { statusCode: 200, body: TASK })
    cy.intercept('GET', '**/workspaces/ws1/members', { statusCode: 200, body: { members: [] } })
    cy.intercept('GET', '**/workspaces/ws1/categories', { statusCode: 200, body: { categories: [] } })
    cy.intercept('GET', '**/workspaces/ws1/tags', { statusCode: 200, body: { tags: [] } })
    visitDashboard()
    cy.get('li.task-card').first().click()
    cy.url().should('include', '/workspaces/ws1/tasks/t1')
  })

  it('pressing Enter on task card navigates to task detail', () => {
    cy.intercept('GET', '**/workspaces/ws1/tasks/t1', { statusCode: 200, body: TASK })
    cy.intercept('GET', '**/workspaces/ws1/members', { statusCode: 200, body: { members: [] } })
    cy.intercept('GET', '**/workspaces/ws1/categories', { statusCode: 200, body: { categories: [] } })
    cy.intercept('GET', '**/workspaces/ws1/tags', { statusCode: 200, body: { tags: [] } })
    visitDashboard()
    cy.get('li.task-card').first().trigger('keydown', { key: 'Enter' })
    cy.url().should('include', '/workspaces/ws1/tasks/t1')
  })
})
