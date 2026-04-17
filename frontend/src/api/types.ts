// ── Auth ──────────────────────────────────────────────────────────────────────
export interface LoginResponse {
  idToken: string
  accessToken: string
  refreshToken: string
  expiresIn: number
  user: UserSummary
}

export interface UserSummary {
  userId: string
  email: string
  displayName: string
  avatarUrl?: string
}

export interface UserProfile extends UserSummary {
  timezone: string
}

export interface SignupRequest {
  email: string
  password: string
  displayName: string
  timezone?: string
}

export interface RefreshResponse {
  idToken: string
  accessToken: string
  expiresIn: number
}

// ── Workspace ─────────────────────────────────────────────────────────────────
export interface Workspace {
  workspaceId: string
  name: string
  description: string
  createdBy: string
  createdAt: number
  updatedAt: number
  role: 'owner' | 'admin' | 'member' | 'viewer'
}

export interface WorkspaceCreateRequest {
  name: string
  description?: string
}

export interface WorkspaceUpdateRequest {
  name?: string
  description?: string
}

// ── Member ────────────────────────────────────────────────────────────────────
export interface WorkspaceMember {
  userId: string
  workspaceId: string
  role: 'owner' | 'admin' | 'member' | 'viewer'
  joinedAt: number
  displayName: string
  email: string
  avatarUrl: string
}

export interface InviteMemberRequest {
  email: string
  role?: 'admin' | 'member' | 'viewer'
}

export interface UpdateRoleRequest {
  role: 'admin' | 'member' | 'viewer'
}

// ── Category ──────────────────────────────────────────────────────────────────
export interface Category {
  workspaceId: string
  categoryId: string
  name: string
  color: string
  createdBy: string
  createdAt: number
}

export interface CategoryRequest {
  name: string
  color?: string
}

// ── Tag ───────────────────────────────────────────────────────────────────────
export interface Tag {
  workspaceId: string
  tagId: string
  name: string
  color: string
  createdBy: string
  createdAt: number
}

export interface TagRequest {
  name: string
  color?: string
}

// ── Task ──────────────────────────────────────────────────────────────────────
export type TaskStatus   = 'todo' | 'in_progress' | 'in_review' | 'done' | 'cancelled'
export type TaskPriority = 'none' | 'low' | 'medium' | 'high' | 'urgent'

export interface TaskTag {
  tagId: string
  name: string
  color: string
}

export interface Task {
  workspaceId: string
  taskId: string
  title: string
  description?: string
  status: TaskStatus
  priority: TaskPriority
  dueDate?: number
  reminderAt?: number
  categoryId?: string
  parentId?: string
  createdBy: string
  createdAt: number
  updatedAt: number
  // enriched fields (from get_task)
  assignees?: UserSummary[]
  tags?: TaskTag[]
  subtasks?: Task[]
}

export interface TaskCreateRequest {
  title: string
  description?: string
  status?: TaskStatus
  priority?: TaskPriority
  dueDate?: number
  reminderAt?: number
  categoryId?: string
  parentId?: string
  tagIds?: string[]
  assigneeIds?: string[]
}

export interface TaskUpdateRequest {
  title?: string
  description?: string
  status?: TaskStatus
  priority?: TaskPriority
  dueDate?: number | null
  reminderAt?: number | null
  categoryId?: string | null
  tagIds?: string[]
  assigneeIds?: string[]
}

export interface TaskListParams {
  status?: TaskStatus | TaskStatus[]
  priority?: TaskPriority | TaskPriority[]
  categoryId?: string
  assigneeMe?: boolean
  parentId?: string
  keyword?: string
  sort?: 'created_at' | 'due_date' | 'priority' | 'sort_order'
  page?: number
  perPage?: number
}

// ── Comment ───────────────────────────────────────────────────────────────────
export interface Comment {
  taskId: string
  commentId: string
  workspaceId: string
  content: string
  createdBy: string
  createdAt: number
  updatedAt: number
}

export interface CommentRequest {
  content: string
}

// ── Notification ──────────────────────────────────────────────────────────────
export interface Notification {
  userId: string
  notificationId: string
  type: string
  title: string
  body: string
  metadata: Record<string, string>
  isRead: boolean
  createdAt: number
}

// ── Discord Settings ──────────────────────────────────────────────────────────
export interface DiscordSettings {
  workspaceId: string
  webhookUrl: string | null
  enabled: boolean
  events: string[]
}

export interface DiscordSettingsRequest {
  webhookUrl?: string | null
  enabled?: boolean
  events?: string[]
}

// ── User settings ─────────────────────────────────────────────────────────────
export interface UpdateProfileRequest {
  displayName: string
  timezone?: string
}

export interface ChangePasswordRequest {
  accessToken: string
  currentPassword: string
  newPassword: string
}

// ── Dashboard ─────────────────────────────────────────────────────────────────
export interface DashboardStats {
  workspaceCount: number
  unreadNotifications: number
  dueTodayCount: number
}

export interface DashboardResponse {
  stats: DashboardStats
  myTasks: Task[]
}

// ── WebSocket events ──────────────────────────────────────────────────────────
export type WsEventType =
  | 'task_created' | 'task_updated' | 'task_deleted'
  | 'comment_created' | 'comment_updated' | 'comment_deleted'
  | 'pong' | 'subscribed' | 'error'

export interface WsEvent {
  event: WsEventType
  taskId?: string
  task?: Task
  commentId?: string
  comment?: Comment
  workspaceId?: string
  message?: string
  ts?: number
}
