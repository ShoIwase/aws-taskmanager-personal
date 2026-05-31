/// <reference types="cypress" />

/**
 * Custom Cypress commands for AWS TaskManager E2E tests.
 *
 * cy.login(email, password) — intercepts auth APIs and sets tokens in localStorage
 *   so subsequent page visits are treated as authenticated.
 */
Cypress.Commands.add('login', (email: string = 'test@example.com', _password: string = 'Password1!') => {
  // Stub the /auth/refresh and /auth/me endpoints that restoreSession() calls
  cy.intercept('POST', '**/auth/refresh', {
    statusCode: 200,
    body: { idToken: 'id-tok', accessToken: 'acc-tok', refreshToken: 'ref-tok', expiresIn: 3600 },
  }).as('refresh')

  cy.intercept('GET', '**/auth/me', {
    statusCode: 200,
    body: { userId: 'u1', email, displayName: 'Test User', timezone: 'Asia/Tokyo' },
  }).as('me')

  // Plant a refresh token so restoreSession() proceeds
  cy.window().then((win) => {
    win.localStorage.setItem('tm_rt', 'ref-tok')
  })
})

declare global {
  // eslint-disable-next-line @typescript-eslint/no-namespace
  namespace Cypress {
    interface Chainable {
      login(email?: string, password?: string): Chainable<void>
    }
  }
}

export {}
