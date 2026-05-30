# AWS TaskManager - DynamoDB 詳細設計

## テーブル設計

### 1. users テーブル

**PK**: `userId` (String, UUID)
**SK**: なし (シンプルキー)

```
{
  "userId": "uuid-123",
  "email": "user@example.com",
  "displayName": "John Doe",
  "avatar": "https://s3.../avatar.jpg",
  "timezone": "Asia/Tokyo",
  "preferredLanguage": "ja",
  "notificationPreferences": {
    "emailReminders": true,
    "taskAssignmentNotifications": true,
    "commentNotifications": true
  },
  "cognitoSub": "cognito-sub-id",       // Cognito連携用
  "createdAt": 1617800000,
  "updatedAt": 1617800000,
  "status": "active"                    // active | suspended | deleted
}
```

**GSI**:
- `email`: `userId` (Emailでのユーザー検索用)

---

### 2. workspaces テーブル

**PK**: `workspaceId` (String, UUID)
**SK**: `metadata` (String, "v1" 固定)

**パーティション戦略**: `workspaceId` でパーティション分散

```
{
  "workspaceId": "ws-123",
  "metadata": "v1",
  "name": "Project Alpha",
  "description": "Team project for Q2 2026",
  "ownerId": "uuid-456",
  "members": [
    {
      "userId": "uuid-456",
      "role": "owner",       // owner | admin | member | viewer
      "joinedAt": 1617800000,
      "status": "active"
    },
    {
      "userId": "uuid-789",
      "role": "member",
      "joinedAt": 1617900000,
      "status": "active"
    }
  ],
  "settings": {
    "defaultTaskStatus": "TODO",
    "defaultTaskPriority": "MEDIUM",
    "visibilityLevel": "private"  // private | internal | public
  },
  "archivedAt": null,
  "createdAt": 1617800000,
  "updatedAt": 1617800000
}
```

**GSI**:
1. **`ownerId-createdAt`**
   - PK: `ownerId`
   - SK: `createdAt` (逆順)
   - 用途: ユーザーが所有するワークスペース一覧

---

### 3. tasks テーブル

**PK**: `workspaceId` (String)
**SK**: `taskId` (String, UUID)

**パーティション戦略**: ワークスペースごとにパーティション

```
{
  "workspaceId": "ws-123",
  "taskId": "task-001",
  "parentTaskId": null,               // サブタスクの場合は親タスクID
  "title": "Design landing page",
  "description": "Create mockups for...",
  "status": "IN_PROGRESS",             // TODO | IN_PROGRESS | REVIEW | DONE | BLOCKED
  "priority": "HIGH",                  // LOW | MEDIUM | HIGH | URGENT
  "dueDate": 1620000000,
  "startDate": 1618000000,
  "estimatedHours": 8,
  "actualHours": 3,
  "assignedTo": ["uuid-789"],          // 複数担当者対応
  "createdBy": "uuid-456",
  "categories": ["design", "frontend"],
  "tags": ["urgent", "client-facing"],
  "attachments": [
    {
      "key": "s3://taskmanager/ws-123/task-001/mockup.pdf",
      "name": "mockup.pdf",
      "uploadedAt": 1617890000
    }
  ],
  "checklist": [
    {
      "id": "check-1",
      "text": "Research competitors",
      "completed": true,
      "completedAt": 1618000000
    },
    {
      "id": "check-2",
      "text": "Create wireframes",
      "completed": false
    }
  ],
  "followers": ["uuid-789"],           // タスクをフォロー中のユーザー
  "createdAt": 1618000000,
  "updatedAt": 1618100000
}
```

**GSI**:
1. **`workspaceId-status`**
   - PK: `workspaceId`
   - SK: `status`
   - 用途: ステータスでフィルタリング

2. **`workspaceId-dueDate`**
   - PK: `workspaceId`
   - SK: `dueDate` (昇順)
   - 用途: 期限が近いタスク表示

3. **`workspaceId-assignedTo`**
   - PK: `workspaceId#assignedTo` (複合)
   - SK: `dueDate`
   - 用途: 担当者のタスク一覧

4. **`workspaceId-createdAt`**
   - PK: `workspaceId`
   - SK: `createdAt` (逆順)
   - 用途: 新規タスク一覧

---

### 4. comments テーブル

**PK**: `taskId` (String)
**SK**: `commentId` (String)

```
{
  "taskId": "task-001",
  "commentId": "comment-123",
  "workspaceId": "ws-123",
  "content": "Let's discuss the approach...",
  "authorId": "uuid-789",
  "mentions": ["uuid-456"],            // @mentions
  "reactions": {
    "👍": ["uuid-456", "uuid-789"],
    "❤️": ["uuid-456"]
  },
  "createdAt": 1618100000,
  "updatedAt": 1618100000,
  "deletedAt": null
}
```

**GSI**: なし (タスクIDで直接アクセス)

---

### 5. notifications テーブル

**PK**: `userId` (String)
**SK**: `notificationId` (String)

**TTL**: `expiresAt` (30日後に自動削除)

```
{
  "userId": "uuid-456",
  "notificationId": "notif-123",
  "type": "TASK_ASSIGNED",            // TASK_ASSIGNED | TASK_DUE | COMMENT_ADDED | MEMBER_JOINED | etc
  "taskId": "task-001",
  "workspaceId": "ws-123",
  "triggeredBy": "uuid-789",          // アクションを起こしたユーザー
  "title": "You've been assigned a task",
  "message": "John assigned you 'Design landing page'",
  "data": {
    "taskTitle": "Design landing page",
    "priority": "HIGH"
  },
  "read": false,
  "readAt": null,
  "actionUrl": "/workspaces/ws-123/tasks/task-001",
  "createdAt": 1618100000,
  "expiresAt": 1620700000              // TTL 用
}
```

**GSI**:
- `userId-createdAt`: ユーザーの通知一覧（新順）
- `userId-read`: 未読通知フィルタリング

---

### 6. workspace-members テーブル (オプション)

**PK**: `workspaceId#userId` (String)
**SK**: `membershipId` (String, UUID)

メンバーシップ管理を簡別するため、別テーブル化も検討

```
{
  "workspaceId#userId": "ws-123#uuid-789",
  "membershipId": "member-123",
  "workspaceId": "ws-123",
  "userId": "uuid-789",
  "role": "member",
  "joinedAt": 1617900000,
  "status": "active",
  "permissions": {
    "canCreateTask": true,
    "canEditOthersTask": false,
    "canDeleteTask": false,
    "canManageMembers": false
  }
}
```

---

## インデックス戦略まとめ

| テーブル | GSI | 用途 |
|---------|-----|------|
| users | email | ユーザー検索 |
| workspaces | ownerId-createdAt | 所有ワークスペース一覧 |
| tasks | workspaceId-status | ステータスフィルタ |
| tasks | workspaceId-dueDate | 期限順ソート |
| tasks | workspaceId-assignedTo | 担当者タスク |
| notifications | userId-createdAt | 通知一覧 |
| notifications | userId-read | 未読フィルタ |

---

## キャパシティ計画

### オンデマンド モード (推奨 - 初期段階)
- RCU/WCU 無制限
- 読み書き実績に応じた課金
- 予測不可能な負荷に対応

### プロビジョニング モード (スケール後)
- RCU: 100-500 per table
- WCU: 50-200 per table
- Auto Scaling: 20-80% utilization target

---

## DynamoDB ベストプラクティス

1. **パーティション設計**: ホットパーティション回避
   - `workspaceId` + ランダム桁 (high-cardinality)

2. **TTL 活用**: 不要データ自動削除
   - notifications: 30日後

3. **メモリ最適化**: 属性圧縮
   - 例: `status` は enum, フルテキストは避ける

4. **一貫性**: 結果整合性でコスト削減
   - 実時間性が不要な場合は eventually consistent

5. **バージョニング**: `metadata` 属性で対応

---

## コスト削減tips

- オンデマンド使用で初期段階はシンプル
- GSI は必要最小限に (読み取りコスト)
- TTL 有効化 (不要データ削除)
- DAX キャッシング (読み取りコスト削減)
