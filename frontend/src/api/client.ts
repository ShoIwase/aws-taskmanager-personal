/**
 * API Client
 *
 * - Attaches the Cognito id-token as Bearer on every request.
 * - On 401, attempts a token refresh once, then redirects to /login.
 * - All requests go through a single base URL from env.
 */
import type {
  LoginResponse,
  RefreshResponse,
  SignupRequest,
  UpdateProfileRequest,
  ChangePasswordRequest,
  UserProfile,
  Workspace,
  WorkspaceCreateRequest,
  WorkspaceUpdateRequest,
  WorkspaceMember,
  InviteMemberRequest,
  UpdateRoleRequest,
  Category,
  CategoryRequest,
  Tag,
  TagRequest,
  Task,
  TaskCreateRequest,
  TaskUpdateRequest,
  TaskListParams,
  Comment,
  CommentRequest,
  Notification,
  DiscordSettings,
  DiscordSettingsRequest,
  DashboardResponse,
} from './types'

const BASE_URL = import.meta.env.VITE_API_ENDPOINT as string

// ── Token storage ─────────────────────────────────────────────────────────────
// Access/id tokens are kept in memory (no localStorage) to reduce XSS exposure.
// Refresh token lives in localStorage — it is long-lived and used only on restart.
let _idToken     = ''
let _accessToken = ''

export function setTokens(id: string, access: string, refresh: string) {
  _idToken     = id
  _accessToken = access
  if (refresh) localStorage.setItem('tm_rt', refresh)
}

export function clearTokens() {
  _idToken = _accessToken = ''
  localStorage.removeItem('tm_rt')
}

export function getAccessToken()  { return _accessToken }
export function getIdToken()      { return _idToken }
export function getRefreshToken() { return localStorage.getItem('tm_rt') ?? '' }
export function hasRefreshToken() { return !!localStorage.getItem('tm_rt') }

// ── Core fetch wrapper ────────────────────────────────────────────────────────
type Method = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'

interface ApiErrorBody {
  error: string
}

class HttpError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message)
  }
}

let _refreshing: Promise<void> | null = null

async function request<T>(
  method: Method,
  path: string,
  body?: unknown,
  retry = true,
): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  if (_idToken) headers['Authorization'] = `Bearer ${_idToken}`

  const resp = await fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })

  if (resp.status === 401 && retry) {
    try {
      await refreshTokens()
      return request<T>(method, path, body, false)
    } catch {
      clearTokens()
      window.location.href = '/login'
      throw new HttpError(401, 'Session expired')
    }
  }

  if (!resp.ok) {
    let message = `HTTP ${resp.status}`
    try {
      const data = (await resp.json()) as ApiErrorBody
      message = data.error ?? message
    } catch { /* ignore */ }
    throw new HttpError(resp.status, message)
  }

  return resp.json() as Promise<T>
}

// Deduplicates concurrent refresh calls — any caller awaits the same in-flight request
async function refreshTokens(): Promise<void> {
  if (_refreshing) return _refreshing
  _refreshing = (async () => {
    const rt = getRefreshToken()
    if (!rt) throw new Error('No refresh token')
    const data = await request<RefreshResponse>('POST', '/auth/refresh', { refreshToken: rt }, false)
    setTokens(data.idToken, data.accessToken, '')
  })().finally(() => { _refreshing = null })
  return _refreshing
}

// ── Auth ──────────────────────────────────────────────────────────────────────
export const auth = {
  signup: (req: SignupRequest) =>
    request<{ userId: string; email: string; emailVerificationRequired: boolean }>(
      'POST', '/auth/signup', req,
    ),

  login: (email: string, password: string) =>
    request<LoginResponse>('POST', '/auth/login', { email, password }, false),

  refresh: () => refreshTokens(),

  me: () => request<UserProfile>('GET', '/auth/me'),

  forgotPassword: (email: string) =>
    request<{ message: string }>('POST', '/auth/forgot-password', { email }),

  updateProfile: (req: UpdateProfileRequest) =>
    request<{ displayName: string; timezone: string }>('PUT', '/auth/me', req),

  changePassword: (req: ChangePasswordRequest) =>
    request<{ message: string }>('POST', '/auth/change-password', req),
}

// ── Dashboard ─────────────────────────────────────────────────────────────────
export const dashboard = {
  get: () => request<DashboardResponse>('GET', '/dashboard'),
}

// ── Workspaces ────────────────────────────────────────────────────────────────
export const workspaces = {
  list: () =>
    request<{ workspaces: Workspace[] }>('GET', '/workspaces'),

  create: (req: WorkspaceCreateRequest) =>
    request<Workspace>('POST', '/workspaces', req),

  get: (wsId: string) =>
    request<Workspace>('GET', `/workspaces/${wsId}`),

  update: (wsId: string, req: WorkspaceUpdateRequest) =>
    request<Workspace>('PUT', `/workspaces/${wsId}`, req),

  delete: (wsId: string) =>
    request<{ message: string }>('DELETE', `/workspaces/${wsId}`),
}

// ── Members ───────────────────────────────────────────────────────────────────
export const members = {
  list: (wsId: string) =>
    request<{ members: WorkspaceMember[] }>('GET', `/workspaces/${wsId}/members`),

  invite: (wsId: string, req: InviteMemberRequest) =>
    request<{ message: string; userId: string; role: string }>(
      'POST', `/workspaces/${wsId}/members`, req,
    ),

  updateRole: (wsId: string, memberId: string, req: UpdateRoleRequest) =>
    request<{ userId: string; role: string }>(
      'PUT', `/workspaces/${wsId}/members/${memberId}`, req,
    ),

  remove: (wsId: string, memberId: string) =>
    request<{ message: string }>('DELETE', `/workspaces/${wsId}/members/${memberId}`),
}

// ── Categories ────────────────────────────────────────────────────────────────
export const categories = {
  list: (wsId: string) =>
    request<{ categories: Category[] }>('GET', `/workspaces/${wsId}/categories`),

  create: (wsId: string, req: CategoryRequest) =>
    request<Category>('POST', `/workspaces/${wsId}/categories`, req),

  update: (wsId: string, catId: string, req: CategoryRequest) =>
    request<Category>('PUT', `/workspaces/${wsId}/categories/${catId}`, req),

  delete: (wsId: string, catId: string) =>
    request<{ message: string }>('DELETE', `/workspaces/${wsId}/categories/${catId}`),
}

// ── Tags ──────────────────────────────────────────────────────────────────────
export const tags = {
  list: (wsId: string) =>
    request<{ tags: Tag[] }>('GET', `/workspaces/${wsId}/tags`),

  create: (wsId: string, req: TagRequest) =>
    request<Tag>('POST', `/workspaces/${wsId}/tags`, req),

  update: (wsId: string, tagId: string, req: TagRequest) =>
    request<Tag>('PUT', `/workspaces/${wsId}/tags/${tagId}`, req),

  delete: (wsId: string, tagId: string) =>
    request<{ message: string }>('DELETE', `/workspaces/${wsId}/tags/${tagId}`),
}

// ── Tasks ─────────────────────────────────────────────────────────────────────
export const tasks = {
  list: (wsId: string, params?: TaskListParams) => {
    const qs = params ? buildQS(params) : ''
    return request<{ tasks: Task[]; total: number; page: number; perPage: number }>(
      'GET', `/workspaces/${wsId}/tasks${qs}`,
    )
  },

  create: (wsId: string, req: TaskCreateRequest) =>
    request<Task>('POST', `/workspaces/${wsId}/tasks`, req),

  get: (wsId: string, taskId: string) =>
    request<Task>('GET', `/workspaces/${wsId}/tasks/${taskId}`),

  update: (wsId: string, taskId: string, req: TaskUpdateRequest) =>
    request<Task>('PUT', `/workspaces/${wsId}/tasks/${taskId}`, req),

  delete: (wsId: string, taskId: string) =>
    request<{ message: string }>('DELETE', `/workspaces/${wsId}/tasks/${taskId}`),
}

// ── Comments ──────────────────────────────────────────────────────────────────
export const comments = {
  list: (wsId: string, taskId: string) =>
    request<{ comments: Comment[] }>('GET', `/workspaces/${wsId}/tasks/${taskId}/comments`),

  create: (wsId: string, taskId: string, req: CommentRequest) =>
    request<Comment>('POST', `/workspaces/${wsId}/tasks/${taskId}/comments`, req),

  update: (wsId: string, taskId: string, commentId: string, req: CommentRequest) =>
    request<Comment>('PATCH', `/workspaces/${wsId}/tasks/${taskId}/comments/${commentId}`, req),

  delete: (wsId: string, taskId: string, commentId: string) =>
    request<{ message: string }>(
      'DELETE', `/workspaces/${wsId}/tasks/${taskId}/comments/${commentId}`,
    ),
}

// ── Notifications ─────────────────────────────────────────────────────────────
export const notifications = {
  list: (limit = 50) =>
    request<{ notifications: Notification[] }>('GET', `/notifications?limit=${limit}`),

  markRead: (notificationIds: string[]) =>
    request<{ updated: number }>('PATCH', '/notifications', { notificationIds }),

  markAllRead: () =>
    request<{ updated: number }>('PATCH', '/notifications', { all: true }),
}

// ── Discord Settings ──────────────────────────────────────────────────────────
export const discordSettings = {
  get: (wsId: string) =>
    request<DiscordSettings>('GET', `/workspaces/${wsId}/settings/discord`),

  update: (wsId: string, req: DiscordSettingsRequest) =>
    request<DiscordSettings>('PUT', `/workspaces/${wsId}/settings/discord`, req),

  delete: (wsId: string) =>
    request<{ message: string }>('DELETE', `/workspaces/${wsId}/settings/discord`),

  test: (wsId: string) =>
    request<{ message: string }>('POST', `/workspaces/${wsId}/settings/discord/test`, {}),
}

// ── Helpers ───────────────────────────────────────────────────────────────────
function buildQS(params: TaskListParams): string {
  const parts: string[] = []
  for (const [key, val] of Object.entries(params as Record<string, unknown>)) {
    if (val === undefined || val === null) continue
    if (Array.isArray(val)) {
      for (const v of val) parts.push(`${key}=${encodeURIComponent(String(v))}`)
    } else {
      parts.push(`${key}=${encodeURIComponent(String(val))}`)
    }
  }
  return parts.length ? `?${parts.join('&')}` : ''
}
