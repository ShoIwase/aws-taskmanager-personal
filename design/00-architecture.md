# AWS TaskManager - アーキテクチャ設計書

**プロジェクト**: AWS ネイティブ タスクマネージャー  
**バージョン**: 1.0 (設計段階)  
**作成日**: 2026-04-04

---

## 1. 概要

既存の Next.js + Supabase ベースのタスクマネージャーを、AWS ネイティブアーキテクチャで一から再構築。スケーラビリティ、コスト最適化、エンタープライズ対応を重視。

### 主要な改善ポイント
- **マネージドサービス活用**: 運用負荷削減、スケーラビリティ向上
- **コスト最適化**: 従量課金モデルの活用
- **高可用性**: マルチAZ 構成、自動フェイルオーバー
- **セキュリティ**: IAM、VPC、暗号化の統合

---

## 2. 全体アーキテクチャ (個人利用・最小コスト版)

```
┌──────────────────────────────┐
│      ユーザー (本人)         │
└──────────────┬───────────────┘
               │
    ┌──────────▼──────────┐
    │   Web UI            │
    │ (Vue 3 + Vite)      │
    └──────────┬──────────┘
               │
    ┌──────────▼──────────────┐
    │  CloudFront + S3        │
    │  (OAC: Origin Access    │
    │   Control)              │
    └──────────┬──────────────┘
               │
    ┌──────────▼──────────────┐
    │  API Gateway (REST)     │
    │                         │
    └──┬──────────────────┬───┘
       │                  │
  ┌────▼────┐      ┌──────▼────────┐
  │  Lambda │      │  Lambda        │
  │ (Python)│      │ (WebSocket)    │
  └────┬────┘      └──────┬────────┘
       │                  │
       │   ┌──────────────┴───┐
       │   │                  │
   ┌───▼───────────┐    ┌─────▼─────────┐
   │  DynamoDB     │    │  ElastiCache  │
   │  (OnDemand)   │    │  (Redis)      │
   └───────────────┘    └───────────────┘

┌────────────────────────────────┐
│  認証・セキュリティ           │
├────────────────────────────────┤
│ - Cognito (Basic Auth)         │
│ - OAC (Origin Access Control)  │
│ - OTP: 不要 (個人利用)         │
└────────────────────────────────┘

┌────────────────────────────────┐
│  非同期処理 & 通知             │
├────────────────────────────────┤
│ - ECS Fargate (Python)         │ ← 学習用
│   ├── リマインダー処理          │
│   └── Discord 通知キュー        │
│ - EventBridge (Cron: 毎時)     │
│ - Discord Webhook              │
│   (SES 不要)                   │
└────────────────────────────────┘

┌────────────────────────────────┐
│  監視・ログ                    │
├────────────────────────────────┤
│ - CloudWatch Logs (最小限)     │
│ - CloudWatch Metrics (基本)    │
│ - WAF: 不要                    │
│ - X-Ray: 不要                 │
└────────────────────────────────┘
```

---

## 3. コンポーネント詳細

### 3.1 フロントエンド
- **技術**: React 19 + TypeScript + Vite
- **ホスティング**: CloudFront + S3 + OAI (Origin Access Identity)
- **特徴**: 
  - SPA (Single Page Application)
  - オフライン対応 (Service Worker)
  - リアルタイム同期 (WebSocket via API Gateway)

### 3.2 バックエンド API
- **API Gateway**
  - REST エンドポイント
  - WebSocket エンドポイント (リアルタイム通信)
  - 認証 (Cognito 統合)
  - レート制限、キャッシング

- **Lambda Function**
  - Node.js 20 runtime + TypeScript
  - ビジネスロジック実装
  - 環境分離 (dev, staging, prod)

### 3.3 データベース
- **DynamoDB (主DB)**
  - テーブル: users, workspaces, tasks, comments, notifications
  - グローバルセカンダリインデックス (GSI) 活用
  - Point-in-time recovery (PITR) 有効化
  - TTL 設定 (一時的なデータの自動削除)

- **ElastiCache (Redis)**
  - WebSocket 接続管理
  - リアルタイムデータキャッシング
  - セッション情報のキャッシング

### 3.4 認証・認可
- **Amazon Cognito**
  - ユーザープール (ユーザー管理)
  - ID Provider 統合 (Google, GitHub)
  - MFA/OTP サポート
  - API Gateway との統合

### 3.5 通知・スケジューリング
- **リマインダー機能**
  - EventBridge ルール (cron式)
  - Lambda トリガー (リマインダー検出)
  - SNS → ユーザーへの配信 (메일, プッシュ)

- **リアルタイム通知**
  - WebSocket via API Gateway
  - ElastiCache 経由で接続マッピング管理

- **Email 送信**
  - Amazon SES (Email, テンプレート)
  - SNS トピック経由で Lambda トリガー

### 3.6 ストレージ
- **S3**
  - フロントエンド静的アセット
  - ユーザーがアップロードなどがあれば (タスク添付ファイル等)
  - CloudFront でキャッシング

---

## 4. データベース設計

### 4.1 主要テーブル

#### users
```
PK: userId (String)
SK: metadata (timestamp updated)
Attributes:
  - email
  - displayName
  - avatar
  - timezone
  - notificationPreferences
  - createdAt
  - updatedAt
```

#### workspaces
```
PK: workspaceId (String)
SK: metadata (timestamp created)
Attributes:
  - name
  - description
  - ownerId (FK -> userId)
  - members (List<{userId, role}>)
  - settings
  - createdAt
  - updatedAt

GSI: ownerId-createdAt
```

#### tasks
```
PK: workspaceId (String)
SK: taskId (String)
Attributes:
  - title
  - description
  - status (TODO | IN_PROGRESS | DONE)
  - priority (LOW | MEDIUM | HIGH)
  - dueDate
  - assignedTo (userId)
  - parentTaskId (for subtasks)
  - categories (List)
  - tags (List)
  - attachments (List<S3 key>)
  - createdBy (userId)
  - createdAt
  - updatedAt

GSI:
  - workspaceId-status (for filtering by status)
  - workspaceId-dueDate (for due date sorting)
  - workspaceId-assignedTo (for user's tasks)
```

#### comments
```
PK: taskId (String)
SK: commentId (String)
Attributes:
  - content
  - authorId (userId)
  - workspaceId
  - createdAt
```

#### notifications
```
PK: userId (String)
SK: notificationId (String)
Attributes:
  - type (TASK_ASSIGNED | TASK_DUE | COMMENT_ADDED | etc)
  - taskId
  - title
  - message
  - read (Boolean)
  - createdAt
  - expiresAt (TTL)

TTL: expiresAt (30日後に自動削除)
```

---

## 5. API 仕様 (概要)

### 認証
```
POST   /auth/signup              (ユーザー登録)
POST   /auth/login               (ログイン)
POST   /auth/refresh             (トークンリフレッシュ)
POST   /auth/logout              (ログアウト)
GET    /auth/me                  (ユーザー情報取得)
```

### ワークスペース
```
GET    /workspaces              (ワークスペース一覧)
POST   /workspaces              (作成)
GET    /workspaces/{id}         (詳細)
PUT    /workspaces/{id}         (更新)
DELETE /workspaces/{id}         (削除)
POST   /workspaces/{id}/invite  (メンバー招待)
```

### タスク
```
GET    /workspaces/{wsId}/tasks           (タスク一覧, フィルタ対応)
POST   /workspaces/{wsId}/tasks           (作成)
GET    /workspaces/{wsId}/tasks/{id}      (詳細)
PUT    /workspaces/{wsId}/tasks/{id}      (更新)
DELETE /workspaces/{wsId}/tasks/{id}      (削除)
POST   /workspaces/{wsId}/tasks/{id}/comments  (コメント追加)
```

### 通知
```
GET    /notifications            (通知一覧)
PUT    /notifications/{id}/read  (既読)
DELETE /notifications/{id}       (削除)
```

### WebSocket (リアルタイム)
```
URL: wss://api.example.com/realtime

Events:
- task:created
- task:updated
- task:deleted
- comment:added
- user:joined (workspace)
- notification:new
```

---

## 6. セキュリティ対策

- **認証**: Cognito + JWT
- **暗号化**:
  - TLS 1.2+ (全通信)
  - DynamoDB 暗号化 (KMS)
  - S3 暗号化 (SSE-S3)
- **IAM**: 最小権限の原則、各 Lambda に assume role
- **API セキュリティ**:
  - CORS 設定
  - Rate limiting
  - Input validation
  - OWASP Top 10 対応
- **監査**: CloudTrail, CloudWatch Logs

---

## 7. デプロイメント戦略

### 環境
- **dev**: 開発環境、本番同様構成
- **staging**: ステージング環境
- **prod**: 本番環境

### CI/CD
- GitHub Actions
- IAC: AWS CloudFormation / Terraform
- コンテナレジストリ: ECR
- Lambda デプロイ: SAM / Serverless Framework

### スケーリング策
- Lambda: 自動スケーリング (同時実行数)
- DynamoDB: オンデマンド または プロビジョニング + Auto Scaling
- API Gateway: 自動スケーリング

---

## 8. コスト見積もり (月額概算)

| サービス | 用途 | 概算費用 |
|---------|------|---------|
| Lambda | API 実行 (1M req) | $20 |
| API Gateway | 1M req | $35 |
| DynamoDB | 100 GB, on-demand | $25 |
| S3 | 1 GB ストレージ | $0.02 |
| CloudFront | 10 GB 転送 | $0.85 |
| Cognito | 50k MAU | $0 (無料枠) |
| ElastiCache | cache.t3.micro | $15 |
| **合計** | | ~**$96/月** |

※ 実際のコストは使用量に応じて変動

---

## 9. マイグレーション計画

1. **フェーズ1**: AWS アーキテクチャ構築 (IaC)
2. **フェーズ2**: バックエンド API 実装
3. **フェーズ3**: フロントエンド実装
4. **フェーズ4**: テスト & チューニング
5. **フェーズ5**: 本番デプロイ

---

## 10. リスク & 対策

| リスク | 対策 |
|--------|------|
| Lambda コールドスタート | Application Load Balancer or Provisioned Concurrency |
| DynamoDB スロットリング | オンデマンド、または Auto Scaling 設定 |
| WebSocket 接続管理 | ElastiCache で接続マッピング |
| コスト爆発 | CloudWatch アラーム、使用量制限設定 |

---

## 11. リポジトリ構成案

```
aws-taskmanager/
├── infrastructure/          # IaC (CloudFormation / Terraform)
│   ├── cloudformation/
│   ├── terraform/
│   └── stack configurations
├── backend/                 # Lambda & API
│   ├── src/
│   │   ├── handlers/
│   │   ├── services/
│   │   ├── models/
│   │   └── utils/
│   ├── tests/
│   ├── serverless.yml / template.yaml
│   └── package.json
├── frontend/                # React UI
│   ├── src/
│   ├── public/
│   ├── vite.config.ts
│   └── package.json
├── scripts/                 # デプロイ & 運用スクリプト
├── docs/                    # ドキュメント
└── README.md
```

---

## 次のステップ

1. [ ] 詳細な API 仕様書作成
2. [ ] DynamoDB 詳細設計・索引戦略
3. [ ] Infrastructure as Code 実装
4. [ ] バックエンド実装開始
5. [ ] E2E テスト設計
