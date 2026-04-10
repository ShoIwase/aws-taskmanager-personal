/**
 * E2E: Notifications
 *
 * Covers: empty state, list rendering, mark-one-read on click,
 * mark-all-read button visibility and invocation,
 * keyboard accessibility (Enter/Space on unread items).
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

const UNREAD = {
  notificationId: 'n1', userId: 'u1',
  title: 'New task assigned', body: 'You were assigned to "Fix bug"',
  isRead: false, createdAt: 1700000000,
}
const READ = {
  notificationId: 'n2', userId: 'u1',
  title: 'Task updated', body: 'Task status changed',
  isRead: true, createdAt: 1699999000,
}

function visitNotifications(notifications: object[] = []) {
  cy.intercept('GET', '**/notifications*', {
    statusCode: 200,
    body: { notifications },
  }).as('listNotif')
  cy.visit('/notifications')
  cy.wait('@listNotif')
}

describe('Notifications page — empty state', () => {
  beforeEach(stubAuth)

  it('shows empty hint when no notifications', () => {
    visitNotifications([])
    cy.contains('通知はありません').should('be.visible')
  })

  it('does not show mark-all button when list is empty', () => {
    visitNotifications([])
    cy.contains('すべて既読にする').should('not.exist')
  })
})

describe('Notifications page — list', () => {
  beforeEach(stubAuth)

  it('renders notification titles', () => {
    visitNotifications([UNREAD, READ])
    cy.contains('New task assigned').should('be.visible')
    cy.contains('Task updated').should('be.visible')
  })

  it('unread item has blue left border class', () => {
    visitNotifications([UNREAD])
    cy.get('li.notif-item.unread').should('have.length', 1)
  })

  it('read item does not have unread class', () => {
    visitNotifications([READ])
    cy.get('li.notif-item.unread').should('have.length', 0)
  })

  it('unread item shows dot indicator', () => {
    visitNotifications([UNREAD])
    cy.get('.unread-dot').should('be.visible')
  })

  it('read item has no dot indicator', () => {
    visitNotifications([READ])
    cy.get('.unread-dot').should('not.exist')
  })
})

describe('Notifications page — mark-all button', () => {
  beforeEach(stubAuth)

  it('mark-all button appears only when unread items exist', () => {
    visitNotifications([UNREAD])
    cy.contains('すべて既読にする').should('be.visible')
  })

  it('mark-all button absent when all items are read', () => {
    visitNotifications([READ])
    cy.contains('すべて既読にする').should('not.exist')
  })

  it('clicking mark-all calls the API', () => {
    cy.intercept('PUT', '**/notifications/read-all', { statusCode: 200, body: { updated: 1 } }).as('markAll')
    visitNotifications([UNREAD])
    cy.contains('すべて既読にする').click()
    cy.wait('@markAll')
    cy.contains('すべて既読にする').should('not.exist')
  })
})

describe('Notifications page — mark single read', () => {
  beforeEach(stubAuth)

  it('clicking an unread notification calls mark-read API', () => {
    cy.intercept('PUT', '**/notifications/read', { statusCode: 200, body: { updated: 1 } }).as('markRead')
    visitNotifications([UNREAD])
    cy.get('li.notif-item.unread').first().click()
    cy.wait('@markRead')
  })

  it('after marking read, item loses unread styling', () => {
    cy.intercept('PUT', '**/notifications/read', { statusCode: 200, body: { updated: 1 } })
    visitNotifications([UNREAD])
    cy.get('li.notif-item.unread').first().click()
    cy.get('li.notif-item.unread').should('have.length', 0)
  })
})

describe('Notifications page — keyboard accessibility', () => {
  beforeEach(stubAuth)

  it('unread item has role="button" and tabindex="0"', () => {
    visitNotifications([UNREAD])
    cy.get('li.notif-item').first()
      .should('have.attr', 'role', 'button')
      .and('have.attr', 'tabindex', '0')
  })

  it('read item has no role="button"', () => {
    visitNotifications([READ])
    cy.get('li.notif-item').first().should('not.have.attr', 'role')
  })

  it('pressing Enter on unread marks it as read', () => {
    cy.intercept('PUT', '**/notifications/read', { statusCode: 200, body: { updated: 1 } }).as('markRead')
    visitNotifications([UNREAD])
    cy.get('li.notif-item.unread').first().trigger('keydown', { key: 'Enter' })
    cy.wait('@markRead')
  })
})
