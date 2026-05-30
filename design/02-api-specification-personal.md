# AWS TaskManager - API 仕様書【個人利用版】

**Base URL**: `https://api.example.com/v1`  
**認証**: Bearer Token (JWT from Cognito)  
**環境**: 本番のみ

---

## 認証エンドポイント

### POST /auth/signup
ユーザー登録

```json
Request:
{
  "email": "user@example.com",
  "password": "SecurePass123!",
  "displayName": "My Name",
  "timezone": "Asia/Tokyo"
}

Response (201):
{
  "userId": "uuid-123",
  "email": "user@example.com",
  "displayName": "My Name",
  "emailVerificationRequired": true
}
```

---

### POST /auth/login
ログイン

```json
Request:
{
  "email": "user@example.com",
  "password": "SecurePass123!"
}

Response (200):
{
  "idToken": "eyJhbGc...",
  "accessToken": "eyJhbGc...",
  "refreshToken": "eyJhbGc...",
  "expiresIn": 3600,
  "user": {
    "userId": "uuid-123",
    "email": "user@example.com",
    "displayName": "My Name"
  }
}
```

---

### GET /auth/me
現在のユーザー情報

```json
Response (200):
{
  "userId": "uuid-123",
  "email": "user@example.com",
  "displayName": "My Name",
  "avatar": "https://s3.../avatar.jpg",
  "timezone": "Asia/Tokyo",
  "discordWebhookUrl": "https://discord.com/api/webhooks/..."
}
```

---

## ワークスペース エンドポイント

### GET /workspaces
ワークスペース一覧

```json
Response (200):
{
  "data": [
    {
      "workspaceId": "ws-123",
      "name": "Personal Tasks",
      "description": "My personal task list",
      "createdAt": 1617800000,
      "taskCount": 24,
      "completedCount": 8
    }
  ]
}
```

### POST /workspaces
ワークスペース作成

```json
Request:
{
  "name": "Work Project",
  "description": "Project tasks"
}

Response (201):
{
  "workspaceId": "ws-new",
  "name": "Work Project",
  "createdAt": 1617800000
}
```

### GET /workspaces/{id}
ワークスペース詳細

```json
Response (200):
{
  "workspaceId": "ws-123",
  "name": "Personal Tasks",
  "description": "...",
  "stats": {
    "taskCount": 24,
    "completedCount": 8,
    "overdueCount": 2
  }
}
```

### PUT /workspaces/{id}
ワークスペース更新

```json
Request:
{
  "name": "Updated Name",
  "description": "Updated description"
}

Response (200): 更新後のワークスペース
```

### DELETE /workspaces/{id}
ワークスペース削除

```
Response (204): No Content
```

---

## タスク エンドポイント

### GET /workspaces/{wsId}/tasks
タスク一覧 (フィルタ対応)

```
Query Parameters:
- status: TODO,IN_PROGRESS,DONE (複数指定可)
- priority: LOW,MEDIUM,HIGH,URGENT
- dueDate.from: timestamp
- dueDate.to: timestamp
- search: キーワード
- limit: 20
- offset: 0

Response (200):
{
  "data": [
    {
      "taskId": "task-001",
      "title": "Design landing",
      "status": "IN_PROGRESS",
      "priority": "HIGH",
      "dueDate": 1620000000,
      "completionPercentage": 50
    }
  ],
  "pagination": {
    "total": 24,
    "limit": 20,
    "offset": 0
  }
}
```

### POST /workspaces/{wsId}/tasks
タスク作成

```json
Request:
{
  "title": "Design landing page",
  "description": "Create mockups...",
  "status": "TODO",
  "priority": "HIGH",
  "dueDate": 1620000000,
  "categories": ["design"],
  "tags": ["urgent"]
}

Response (201):
{
  "taskId": "task-001",
  "title": "Design landing page",
  "createdAt": 1618000000
}
```

### GET /workspaces/{wsId}/tasks/{id}
タスク詳細

```json
Response (200):
{
  "taskId": "task-001",
  "title": "Design landing page",
  "description": "...",
  "status": "IN_PROGRESS",
  "priority": "HIGH",
  "dueDate": 1620000000,
  "categories": ["design"],
  "tags": ["urgent"],
  "checklist": [
    {
      "id": "check-1",
      "text": "Research",
      "completed": true
    }
  ],
  "comments": [
    {
      "commentId": "comment-1",
      "content": "...",
      "authorId": "uuid-123",
      "createdAt": 1618100000
    }
  ],
  "createdAt": 1618000000,
  "updatedAt": 1618100000
}
```

### PUT /workspaces/{wsId}/tasks/{id}
タスク更新

```json
Request: (差分更新)
{
  "status": "DONE",
  "priority": "MEDIUM"
}

Response (200): 更新後のタスク
```

### DELETE /workspaces/{wsId}/tasks/{id}
タスク削除

```
Response (204): No Content
```

---

## コメント エンドポイント

### POST /workspaces/{wsId}/tasks/{taskId}/comments
コメント追加

```json
Request:
{
  "content": "Let's discuss..."
}

Response (201):
{
  "commentId": "comment-123",
  "taskId": "task-001",
  "content": "Let's discuss...",
  "createdAt": 1618100000
}
```

---

## 通知 エンドポイント

### GET /notifications
通知一覧 (最新 30 個)

```json
Response (200):
{
  "data": [
    {
      "notificationId": "notif-1",
      "type": "TASK_DUE",
      "title": "Task due soon",
      "message": "Design landing page',
      "read": false,
      "createdAt": 1618100000
    }
  ],
  "unreadCount": 5
}
```

### PUT /notifications/{id}/read
通知既読化

```
Response (200):
{
  "notificationId": "notif-1",
  "read": true,
  "readAt": 1618110000
}
```

---

## 設定 エンドポイント

### GET /settings
ユーザー設定取得

```json
Response (200):
{
  "userId": "uuid-123",
  "timezone": "Asia/Tokyo",
  "discordWebhookUrl": "https://discord.com/api/webhooks/...",
  "reminderTime": "09:00",
  "notificationPreferences": {
    "taskDue": true,
    "taskAssigned": true,
    "commentAdded": true
  }
}
```

### PUT /settings
ユーザー設定更新

```json
Request:
{
  "timezone": "Asia/Tokyo",
  "discordWebhookUrl": "https://discord.com/api/webhooks/...",
  "reminderTime": "09:00"
}

Response (200): 更新後の設定
```

---

## WebSocket エンドポイント

**URL**: `wss://api.example.com/realtime?token=eyJhbGc...`

### 接続フロー

```
1. Client → Server: $connect
   - Token validation
   - Connection ID 記録 (Redis)

2. Client → Server: 
{
  "action": "subscribe",
  "workspaceId": "ws-123"
}

3. Server → Client: (リアルタイムイベント)
{
  "type": "task:updated",
  "workspaceId": "ws-123",
  "data": { "taskId": "task-001", "status": "DONE" }
}

4. Client → Server: $disconnect
   - クリーンアップ、接続削除
```

### イベント一覧

**task:created**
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

**task:updated**
```json
{
  "type": "task:updated",
  "workspaceId": "ws-123",
  "taskId": "task-001",
  "changes": {
    "status": "DONE",
    "priority": "HIGH"
  }
}
```

**task:deleted**
```json
{
  "type": "task:deleted",
  "workspaceId": "ws-123",
  "taskId": "task-001"
}
```

**comment:added**
```json
{
  "type": "comment:added",
  "workspaceId": "ws-123",
  "taskId": "task-001",
  "data": {
    "commentId": "comment-123",
    "content": "Comment text",
    "authorId": "uuid-456"
  }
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

---

## レート制限

**個人利用のため、制限は緩め**:

- REST API: 1000 req/sec per account
- WebSocket: 10 concurrent connections
- Reconnect: 指数バックオフ (1s, 2s, 4s, ...)

---

## 認証フロー

```
1. User: POST /auth/signup
   → Cognito: ユーザー登録

2. User: POST /auth/login
   → Cognito: 認証
   → 返却: idToken + accessToken + refreshToken

3. API Call: GET /workspaces (Bearer accessToken)
   → API Gateway: JWT Authorizer 検証
   → Lambda: ビジネスロジック処理

4. Token 期限切れ: POST /auth/refresh (refreshToken)
   → 新規 accessToken 取得
```

---

## 実装の注意点

### Vue Frontend

```javascript
// Cognito Auth
import { Amplify, Auth } from 'aws-amplify';

Amplify.configure({
  Auth: {
    region: 'ap-northeast-1',
    userPoolId: 'ap-northeast-1_xxxxx',
    userPoolWebClientId: 'xxxxx'
  }
});

// API Calls
import axios from 'axios';
const api = axios.create({
  baseURL: 'https://api.example.com/v1',
  headers: {
    'Authorization': `Bearer ${accessToken}`
  }
});

// WebSocket
const ws = new WebSocket('wss://api.example.com/realtime?token=' + accessToken);
ws.onmessage = (event) => {
  const message = JSON.parse(event.data);
  // Handle task:updated, comment:added, etc
};
```

### Python Backend (Lambda)

```python
import json
import boto3
import os
from decimal import Decimal
from datetime import datetime

dynamodb = boto3.resource('dynamodb')
tasks_table = dynamodb.Table(os.environ['TASKS_TABLE'])

def get_tasks_handler(event, context):
    """GET /workspaces/{wsId}/tasks"""
    workspace_id = event['pathParameters']['workspaceId']
    
    # Query DynamoDB
    response = tasks_table.query(
        KeyConditionExpression='workspaceId = :wsId',
        ExpressionAttributeValues={
            ':wsId': workspace_id
        }
    )
    
    return {
        'statusCode': 200,
        'body': json.dumps({
            'data': response['Items'],
            'count': response['Count']
        })
    }
```

### Discord Webhook (ECS Task)

```python
import aiohttp
import json

async def send_discord_reminder(reminder_list):
    """Send reminders to Discord"""
    webhook_url = os.environ['DISCORD_WEBHOOK_URL']
    
    for reminder in reminder_list:
        embed = {
            "title": f"🔔 Reminder: {reminder['title']}",
            "description": f"Due: {reminder['dueDate']}",
            "color": 3447003  # Blue
        }
        
        payload = {
            "embeds": [embed]
        }
        
        async with aiohttp.ClientSession() as session:
            await session.post(webhook_url, json=payload)
```

---

## テスト例

```bash
# Login
curl -X POST https://api.example.com/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "..."}' \
  | jq '.accessToken' > token.txt

TOKEN=$(cat token.txt)

# Create Task
curl -X POST https://api.example.com/v1/workspaces/ws-123/tasks \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Test Task",
    "status": "TODO",
    "priority": "HIGH",
    "dueDate": 1620000000
  }' | jq .

# Get Tasks
curl -X GET 'https://api.example.com/v1/workspaces/ws-123/tasks?status=TODO' \
  -H "Authorization: Bearer $TOKEN" | jq .
```
