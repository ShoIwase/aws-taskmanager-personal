# AWS TaskManager - API 仕様書

**Base URL**: `https://api.example.com/v1`  
**認証**: Bearer Token (JWT from Cognito)

---

## 認証エンドポイント

### POST /auth/signup

ユーザー登録

**Request**:
```json
{
  "email": "user@example.com",
  "password": "SecurePass123!",
  "displayName": "John Doe",
  "timezone": "Asia/Tokyo"
}
```

**Response** (201):
```json
{
  "userId": "uuid-123",
  "email": "user@example.com",
  "displayName": "John Doe",
  "emailVerificationRequired": true
}
```

**Errors**:
- `409`: Email already exists
- `400`: Invalid input

---

### POST /auth/login

ユーザーログイン

**Request**:
```json
{
  "email": "user@example.com",
  "password": "SecurePass123!"
}
```

**Response** (200):
```json
{
  "idToken": "eyJhbGc...",
  "accessToken": "eyJhbGc...",
  "refreshToken": "eyJhbGc...",
  "expiresIn": 3600,
  "user": {
    "userId": "uuid-123",
    "email": "user@example.com",
    "displayName": "John Doe"
  }
}
```

---

### POST /auth/refresh

トークンリフレッシュ

**Request**:
```json
{
  "refreshToken": "eyJhbGc..."
}
```

**Response** (200):
```json
{
  "idToken": "eyJhbGc...",
  "accessToken": "eyJhbGc...",
  "expiresIn": 3600
}
```

---

### GET /auth/me

現在のユーザー情報取得

**Authorization**: Required

**Response** (200):
```json
{
  "userId": "uuid-123",
  "email": "user@example.com",
  "displayName": "John Doe",
  "avatar": "https://s3.../avatar.jpg",
  "timezone": "Asia/Tokyo",
  "notificationPreferences": {
    "emailReminders": true
  }
}
```

---

## ワークスペース エンドポイント

### GET /workspaces

ユーザーのワークスペース一覧取得

**Authorization**: Required

**Query Parameters**:
- `limit`: 10 (default)
- `offset`: 0 (default)

**Response** (200):
```json
{
  "data": [
    {
      "workspaceId": "ws-123",
      "name": "Project Alpha",
      "description": "Team project",
      "ownerId": "uuid-456",
      "memberCount": 5,
      "taskCount": 24,
      "createdAt": 1617800000,
      "members": [
        {
          "userId": "uuid-456",
          "displayName": "John",
          "role": "owner"
        }
      ]
    }
  ],
  "pagination": {
    "total": 8,
    "limit": 10,
    "offset": 0
  }
}
```

---

### POST /workspaces

ワークスペース新規作成

**Authorization**: Required

**Request**:
```json
{
  "name": "New Project",
  "description": "Description...",
  "visibilityLevel": "private"
}
```

**Response** (201):
```json
{
  "workspaceId": "ws-new",
  "name": "New Project",
  "ownerId": "uuid-123",
  "createdAt": 1617800000
}
```

---

### GET /workspaces/{workspaceId}

ワークスペース詳細取得

**Authorization**: Required

**Response** (200):
```json
{
  "workspaceId": "ws-123",
  "name": "Project Alpha",
  "description": "Team project",
  "ownerId": "uuid-456",
  "members": [
    {
      "userId": "uuid-456",
      "displayName": "John",
      "role": "owner",
      "joinedAt": 1617800000
    }
  ],
  "settings": {
    "defaultTaskStatus": "TODO",
    "defaultTaskPriority": "MEDIUM"
  },
  "stats": {
    "taskCount": 24,
    "completedTaskCount": 8,
    "overdueTaskCount": 2
  }
}
```

---

### PUT /workspaces/{workspaceId}

ワークスペース更新

**Authorization**: Required (owner/admin のみ)

**Request**:
```json
{
  "name": "Updated Project Name",
  "description": "Updated description"
}
```

**Response** (200): 更新後のワークスペース情報

---

### DELETE /workspaces/{workspaceId}

ワークスペース削除

**Authorization**: Required (owner のみ)

**Response** (204): No Content

---

### POST /workspaces/{workspaceId}/invite

メンバー招待

**Authorization**: Required (owner/admin のみ)

**Request**:
```json
{
  "email": "newmember@example.com",
  "role": "member"
}
```

**Response** (200):
```json
{
  "invitationId": "inv-123",
  "status": "pending",
  "expiresAt": 1617886400
}
```

---

## タスク エンドポイント

### GET /workspaces/{workspaceId}/tasks

タスク一覧取得 (フィルタ対応)

**Authorization**: Required

**Query Parameters**:
```
- status: TODO,IN_PROGRESS,DONE (複数指定可, カンマ区切り)
- priority: LOW,MEDIUM,HIGH,URGENT
- assignedTo: userId
- categories: design,frontend
- tags: urgent
- dueDate.from: timestamp
- dueDate.to: timestamp
- search: キーワード (title+description)
- sortBy: dueDate,createdAt,priority (default: createdAt)
- sortOrder: asc,desc (default: asc)
- limit: 20
- offset: 0
```

**Response** (200):
```json
{
  "data": [
    {
      "taskId": "task-001",
      "workspaceId": "ws-123",
      "title": "Design landing page",
      "status": "IN_PROGRESS",
      "priority": "HIGH",
      "dueDate": 1620000000,
      "assignedTo": ["uuid-789"],
      "categories": ["design"],
      "tags": ["urgent"],
      "completionPercentage": 50,
      "subtaskCount": 2,
      "completedSubtaskCount": 1,
      "commentCount": 3,
      "createdAt": 1618000000,
      "updatedAt": 1618100000
    }
  ],
  "pagination": {
    "total": 24,
    "limit": 20,
    "offset": 0
  }
}
```

---

### POST /workspaces/{workspaceId}/tasks

タスク新規作成

**Authorization**: Required

**Request**:
```json
{
  "title": "Design landing page",
  "description": "Create mockups for...",
  "status": "TODO",
  "priority": "HIGH",
  "dueDate": 1620000000,
  "assignedTo": ["uuid-789"],
  "categories": ["design"],
  "tags": ["urgent"],
  "estimatedHours": 8
}
```

**Response** (201):
```json
{
  "taskId": "task-001",
  "workspaceId": "ws-123",
  "title": "Design landing page",
  "createdAt": 1618000000
}
```

---

### GET /workspaces/{workspaceId}/tasks/{taskId}

タスク詳細取得

**Authorization**: Required

**Response** (200):
```json
{
  "taskId": "task-001",
  "workspaceId": "ws-123",
  "title": "Design landing page",
  "description": "Create mockups...",
  "status": "IN_PROGRESS",
  "priority": "HIGH",
  "dueDate": 1620000000,
  "startDate": 1618000000,
  "estimatedHours": 8,
  "actualHours": 3,
  "assignedTo": ["uuid-789"],
  "createdBy": "uuid-456",
  "categories": ["design"],
  "tags": ["urgent"],
  "attachments": [
    {
      "key": "s3://bucket/file.pdf",
      "name": "mockup.pdf",
      "uploadedAt": 1618000000
    }
  ],
  "checklist": [
    {
      "id": "check-1",
      "text": "Research competitors",
      "completed": true
    }
  ],
  "subtasks": [
    {
      "taskId": "task-002",
      "title": "Wireframe",
      "status": "DONE"
    }
  ],
  "comments": [
    {
      "commentId": "comment-1",
      "authorId": "uuid-789",
      "content": "Let's discuss...",
      "createdAt": 1618100000
    }
  ],
  "followers": ["uuid-789"],
  "createdAt": 1618000000,
  "updatedAt": 1618100000
}
```

---

### PUT /workspaces/{workspaceId}/tasks/{taskId}

タスク更新

**Authorization**: Required (作成者または assigned)

**Request** (差分更新):
```json
{
  "status": "DONE",
  "priority": "MEDIUM",
  "assignedTo": ["uuid-789", "uuid-111"]
}
```

**Response** (200): 更新後のタスク情報

---

### DELETE /workspaces/{workspaceId}/tasks/{taskId}

タスク削除

**Authorization**: Required (作成者または admin)

**Response** (204): No Content

---

### POST /workspaces/{workspaceId}/tasks/{taskId}/comments

コメント追加

**Authorization**: Required

**Request**:
```json
{
  "content": "Let's discuss the approach...",
  "mentions": ["uuid-456", "uuid-789"]
}
```

**Response** (201):
```json
{
  "commentId": "comment-123",
  "taskId": "task-001",
  "authorId": "uuid-456",
  "content": "Let's discuss...",
  "createdAt": 1618100000
}
```

---

## 通知 エンドポイント

### GET /notifications

通知一覧取得

**Authorization**: Required

**Query Parameters**:
- `read`: true,false
- `type`: TASK_ASSIGNED,COMMENT_ADDED
- `limit`: 20
- `offset`: 0

**Response** (200):
```json
{
  "data": [
    {
      "notificationId": "notif-123",
      "type": "TASK_ASSIGNED",
      "title": "You've been assigned a task",
      "message": "John assigned you 'Design landing page'",
      "taskId": "task-001",
      "workspaceId": "ws-123",
      "read": false,
      "actionUrl": "/workspaces/ws-123/tasks/task-001",
      "createdAt": 1618100000
    }
  ],
  "unreadCount": 5
}
```

---

### PUT /notifications/{notificationId}/read

通知既読

**Authorization**: Required

**Response** (200):
```json
{
  "notificationId": "notif-123",
  "read": true,
  "readAt": 1618110000
}
```

---

### DELETE /notifications/{notificationId}

通知削除

**Authorization**: Required

**Response** (204): No Content

---

## WebSocket エンドポイント

**URL**: `wss://api.example.com/realtime`

**認証**: URL パラメータで token 渡し
```
wss://api.example.com/realtime?token=eyJhbGc...
```

### イベント (Server -> Client)

#### task:created
```json
{
  "type": "task:created",
  "workspaceId": "ws-123",
  "data": {
    "taskId": "task-001",
    "title": "New task",
    "createdBy": "uuid-456"
  }
}
```

#### task:updated
```json
{
  "type": "task:updated",
  "workspaceId": "ws-123",
  "taskId": "task-001",
  "changes": {
    "status": "DONE",
    "updatedAt": 1618110000
  }
}
```

#### comment:added
```json
{
  "type": "comment:added",
  "workspaceId": "ws-123",
  "taskId": "task-001",
  "data": {
    "commentId": "comment-123",
    "authorId": "uuid-456",
    "content": "Comment text"
  }
}
```

#### notification:new
```json
{
  "type": "notification:new",
  "data": {
    "notificationId": "notif-123",
    "type": "TASK_ASSIGNED",
    "title": "You've been assigned"
  }
}
```

### クライアント -> サーバー

#### subscribe
```json
{
  "action": "subscribe",
  "workspaceId": "ws-123"
}
```

#### unsubscribe
```json
{
  "action": "unsubscribe",
  "workspaceId": "ws-123"
}
```

---

## ステータスコード

| Code | 説明 |
|------|------|
| 200 | OK |
| 201 | Created |
| 204 | No Content |
| 400 | Bad Request |
| 401 | Unauthorized |
| 403 | Forbidden |
| 404 | Not Found |
| 409 | Conflict |
| 429 | Too Many Requests |
| 500 | Internal Server Error |

---

## エラーレスポンス

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "message": "Email is required",
    "details": {
      "field": "email"
    }
  }
}
```
