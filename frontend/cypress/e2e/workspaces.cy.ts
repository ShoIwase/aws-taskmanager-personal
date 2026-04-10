/**
 * E2E: Workspace management
 *
 * Covers: list, create (success & error), delete (owner-only),
 * navigation to tasks/members/settings pages.
 */

const WS1 = {
  workspaceId: 'ws1', name: 'Alpha Project', description: 'First workspace',
  role: 'owner', createdAt: 1000, updatedAt: 1000,
}
const WS2 = {
  workspaceId: 'ws2', name: 'Beta Team', description: '',
  role: 'member', createdAt: 1001, updatedAt: 1001,
}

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

function visitWorkspaces(workspaces = [WS1, WS2]) {
  cy.intercept('GET', '**/workspaces', { statusCode: 200, body: { workspaces } }).as('listWs')
  cy.visit('/workspaces')
  cy.wait('@listWs')
}

describe('Workspaces list', () => {
  beforeEach(stubAuth)

  it('shows workspace cards', () => {
    visitWorkspaces()
    cy.contains('Alpha Project').should('be.visible')
    cy.contains('Beta Team').should('be.visible')
  })

  it('shows empty state when no workspaces', () => {
    visitWorkspaces([])
    cy.contains('まだワークスペースがありません').should('be.visible')
  })

  it('owner sees delete button; member does not', () => {
    visitWorkspaces()
    // Only WS1 (owner) should have a danger button
    cy.get('.btn-danger').should('have.length', 1)
    cy.get('.btn-danger').should('have.attr', 'aria-label').and('include', 'Alpha Project')
  })

  it('role badge shows correct role', () => {
    visitWorkspaces()
    cy.get('.role-badge').first().should('have.text', 'owner')
  })
})

describe('Workspace creation', () => {
  beforeEach(stubAuth)

  it('create form toggles on button click', () => {
    visitWorkspaces([])
    cy.get('.create-form').should('not.exist')
    cy.contains('button', '+ 新規作成').click()
    cy.get('.create-form').should('be.visible')
    cy.contains('button', '+ 新規作成').click()
    cy.get('.create-form').should('not.exist')
  })

  it('create button is disabled when name is empty', () => {
    visitWorkspaces([])
    cy.contains('button', '+ 新規作成').click()
    cy.get('.form-actions .btn-primary').should('be.disabled')
  })

  it('creates workspace and closes form on success', () => {
    cy.intercept('POST', '**/workspaces', {
      statusCode: 201,
      body: { workspaceId: 'ws-new', name: 'New WS', description: '', role: 'owner', createdAt: 9999, updatedAt: 9999 },
    }).as('create')
    cy.intercept('GET', '**/workspaces/ws-new/tasks*', { statusCode: 200, body: { tasks: [], total: 0 } })
    cy.intercept('GET', '**/workspaces/ws-new/categories', { statusCode: 200, body: { categories: [] } })
    cy.intercept('GET', '**/workspaces/ws-new/tags', { statusCode: 200, body: { tags: [] } })
    cy.intercept('GET', '**/workspaces/ws-new/members', { statusCode: 200, body: { members: [] } })

    visitWorkspaces([])
    cy.contains('button', '最初のワークスペースを作成').click()
    cy.get('#ws-name').type('New WS')
    cy.get('.form-actions .btn-primary').click()
    cy.wait('@create')
    // After creation, should navigate to the new workspace
    cy.url().should('include', '/workspaces/ws-new')
  })

  it('shows error message when creation fails', () => {
    cy.intercept('POST', '**/workspaces', {
      statusCode: 500,
      body: { error: 'Internal server error' },
    }).as('createFail')

    visitWorkspaces([])
    cy.contains('button', '+ 新規作成').click()
    cy.get('#ws-name').type('Fail WS')
    cy.get('.form-actions .btn-primary').click()
    cy.wait('@createFail')
    cy.get('.error-msg[role="alert"]').should('be.visible')
  })

  it('cancel button hides the form', () => {
    visitWorkspaces([])
    cy.contains('button', '+ 新規作成').click()
    cy.get('.form-actions .btn-ghost').contains('キャンセル').click()
    cy.get('.create-form').should('not.exist')
  })
})

describe('Workspace deletion', () => {
  beforeEach(stubAuth)

  it('prompts confirmation before deleting', () => {
    cy.intercept('DELETE', '**/workspaces/ws1', { statusCode: 204, body: {} }).as('delete')
    visitWorkspaces([WS1])
    // stub window.confirm to return false (cancel)
    cy.window().then(win => cy.stub(win, 'confirm').returns(false))
    cy.get('.btn-danger').click()
    cy.get('@delete').should('not.have.been.called')
  })
})

describe('Workspace navigation', () => {
  beforeEach(stubAuth)

  it('clicking workspace name navigates to tasks view', () => {
    cy.intercept('GET', '**/workspaces/ws1/tasks*', { statusCode: 200, body: { tasks: [], total: 0 } })
    cy.intercept('GET', '**/workspaces/ws1/categories', { statusCode: 200, body: { categories: [] } })
    cy.intercept('GET', '**/workspaces/ws1/tags', { statusCode: 200, body: { tags: [] } })
    cy.intercept('GET', '**/workspaces/ws1/members', { statusCode: 200, body: { members: [] } })
    visitWorkspaces([WS1])
    cy.get('.ws-name').first().click()
    cy.url().should('include', '/workspaces/ws1')
  })
})
