# AWS TaskManager - インフラストラクチャ設計

## デプロイメント戦略

### 環境構成

| 環境 | VPC | RDS | DynamoDB | Lambda | 用途 |
|-----|-----|-----|----------|--------|------|
| dev | Shared | - | On-demand | On-demand | 開発・テスト |
| staging | Shared | - | On-demand | On-demand | UAT・リリース前テスト |
| prod | Private | - | Provisioned | Provisioned | 本番運用 |

---

## AWS サービス構成

### 1. ネットワーク

```
AWS Region: ap-northeast-1 (Tokyo)

Public Subnets (Web Layer):
  - AZ-1a: 10.0.1.0/24
  - AZ-1c: 10.0.2.0/24

Private Subnets (Application Layer):
  - AZ-1a: 10.0.11.0/24
  - AZ-1c: 10.0.12.0/24

Private Subnets (Database Layer):
  - AZ-1a: 10.0.21.0/24
  - AZ-1c: 10.0.22.0/24

IGW: Internet Gateway
NAT GW: NAT Gateway (AZ毎)
VPC Endpoints: S3, DynamoDB
```

### 2. 認証・認可

**Amazon Cognito**
- ユーザープール: `TaskManagerUserPool`
- ID Provider 統合:
  - Google OAuth 2.0
  - GitHub OAuth 2.0
  - メール+パスワード
- MFA/OTP: 有効化
- パスワードポリシー: 複雑性要件

---

### 3. API Gateway

**REST API** (`api-rest`)
```
GET /health ────────> Lambda (health-check) ────┐
                                                 ├─> DynamoDB
POST /auth/* ───────> Lambda (auth) ────────────┤
                                                 └─> Cognito
GET/POST /workspaces/* ──> Lambda (workspace) ──┐
                                                 ├─> DynamoDB
GET/POST /tasks/* ───────> Lambda (tasks) ──────┤

Features:
- Authentication: Cognito Authorizer
- Logging: CloudWatch Logs
- Throttling: 1000 req/s (global), 100 req/s (per IP)
- Caching: 300s (GET のみ)
- CORS: https://app.example.com
```

**WebSocket API** (`api-websocket`)
```
$connect ──────────> Lambda (ws-connect) ──────────────┐
                                                        ├─> ElastiCache
$disconnect ──────> Lambda (ws-disconnect) ────────────┤

Route: task:update
Route: comment:add
Route: user:presence

Features:
- Connection TTL: 2 hours
- Message size: 128 KB max
- Max concurrent connections: 10K (scaling可能)
```

---

### 4. Lambda 関数

#### REST API Lambda

```
project/backend/
├── src/
│   ├── handlers/
│   │   ├── auth.ts (signup, login, refresh)
│   │   ├── workspaces.ts (CRUD)
│   │   ├── tasks.ts (CRUD, filter)
│   │   ├── comments.ts
│   │   ├── notifications.ts
│   │   └── health.ts
│   ├── services/
│   │   ├── TaskService.ts
│   │   ├── WorkspaceService.ts
│   │   ├── NotificationService.ts
│   │   └── AuthService.ts
│   ├── models/
│   │   ├── Task.ts
│   │   ├── Workspace.ts
│   │   └── User.ts
│   ├── middleware/
│   │   ├── auth.ts (JWT validation)
│   │   ├── errorHandler.ts
│   │   └── logger.ts
│   └── utils/
│       ├── dynamodb.ts (DDB client)
│       ├── s3.ts (S3 utility)
│       └── validators.ts

Config:
- Runtime: Node.js 20
- Memory: 512 MB (min), 1024 MB (prod)
- Timeout: 30s (API), 60s (async)
- Ephemeral Storage: 512 MB (default)
- Concurrency: Auto (on-demand)
- Layers: shared-libs (npm packages)
```

#### WebSocket Lambda

```
src/websocket/
├── handlers/
│   ├── connect.ts (DDB connections テーブル記録)
│   ├── disconnect.ts (クリーンアップ)
│   ├── task-update.ts (broadcast)
│   ├── comment-add.ts (broadcast)
│   └── presence.ts (user がオンライン)
└── services/
    ├── ConnectionManager.ts (ElastiCache)
    └── MessageBroadcaster.ts

Config:
- Runtime: Node.js 20
- Memory: 256 MB
- Timeout: 30s
- Concurrency: 100 (provisioned)
```

#### スケジュール Lambda (リマインダー)

```
schedule/
├── reminder-checker.ts (1時間ごと実行)
│   1. DynamoDB スキャン (dueDate が近いタスク)
│   2. ユーザーの通知設定確認
│   3. SNS/SES publish
└── notification-cleaner.ts (日次実行)
    1. TTL済みデータ削除

Rate:
- reminder-checker: cron(0 * * * * *) (1時間毎)
- notification-cleaner: cron(0 3 * * * *) (UTC 3:00)
```

---

### 5. DynamoDB

```
Tables:

1. users (on-demand / provisioned)
   - PK: userId
   - GSI: email-idx
   - Backup: Point-in-time recovery (35日)

2. workspaces (on-demand)
   - PK: workspaceId / SK: metadata
   - GSI: ownerId-createdAt
   - TTL: (no)

3. tasks (provisioned in prod)
   - PK: workspaceId / SK: taskId
   - GSI: status, dueDate, assignedTo, createdAt
   - Backup: Daily snapshots
   - StreamSpecification: New and Old Images (Lambda stream processor)

4. comments (on-demand)
   - PK: taskId / SK: commentId
   - TTL: (no)

5. notifications (on-demand)
   - PK: userId / SK: notificationId
   - GSI: read, createdAt
   - TTL: expiresAt (30日)

6. workspace-members (on-demand)
   - PK: workspaceId#userId
   - Backup: (no)

7. connections (on-demand via ElastiCache)
   - ConnectionId -> UserId, WorkspaceId mapping
   - TTL: 2 hours (自動削除)
```

**Capacity Planning (Production)**:

| Table | RCU | WCU | Notes |
|-------|-----|-----|-------|
| users | 100 | 50 | Read-heavy |
| workspaces | 50 | 20 | Balanced |
| tasks | 500 | 200 | High write (comments) |
| comments | 100 | 100 | Balanced |
| notifications | 200 | 100 | Write-heavy |

---

### 6. ElastiCache (Redis)

```
Cluster: `taskmanager-redis`
- Node type: cache.t3.medium
- Number of nodes: 2 (Multi-AZ)
- Parameter group: custom
  - maxmemory-policy: allkeys-lru
  - timeout: 300

Usage:
- WebSocket connection mapping
- Session caching
- Rate limit tracking
- Real-time task updates cache

Monitoring:
- CPU utilization < 75%
- Evictions < 1%
- Connection count < 65K
```

---

### 7. S3 & CloudFront

```
Buckets:

1. taskmanager-app-bucket (Frontend)
   - Index: index.html
   - 404: index.html (SPA)
   - Versioning: Enabled
   - Encryption: SSE-S3
   - Block Public Access: Yes
   - CloudFront OAI access

2. taskmanager-uploads-bucket (User Uploads)
   - Uploads/ prefix
   - Encryption: SSE-S3
   - CORS: configured for app domain
   - Lifecycle: 90日後削除

3. taskmanager-logs-bucket (Application Logs)
   - CloudWatch Logs -> S3 (Daily)
   - ALB Logs
   - Retention: 1年

CloudFront Distribution:
- Origin 1: S3 (taskmanager-app-bucket) + OAI
- Origin 2: API Gateway (api.example.com)
- Behaviors:
  - /api/* ────> API Gateway (no cache)
  - /*.js, *.css ────> S3 (cache 1 year)
  - / ────────────> S3 (cache 1 hour)
- HTTPS: ACM Certificate
- WAF: OWASP Top 10 Rules
```

---

### 8. CloudWatch & X-Ray

```
Logs:
- /aws/lambda/rest-api (INFO)
- /aws/lambda/websocket (INFO)
- /aws/apigateway/rest-api (INFO)
- /aws/lambda/schedule (WARN)

Metrics:
- Lambda: Duration, Errors, Throttles
- API Gateway: 4XX, 5XX errors
- DynamoDB: RCU, WCU, UserErrors
- ElastiCache: CPU, EvictionRate

Alarms:
- Lambda Error Rate > 1% -> SNS (Slack)
- API 5XX > 10 in 1 min -> PagerDuty
- DynamoDB Throttling -> Auto Scaling
- ElastiCache CPU > 75% -> Alert

X-Ray:
- Trace sampling: 10% (prod), 100% (dev)
- Service Map: Lambda -> DynamoDB -> S3
- Latency analysis
```

---

### 9. CodePipeline / CodeBuild

```
Pipeline: `taskmanager-pipeline`

Stages:
1. Source (GitHub)
   - Repository: aws-taskmanager
   - Branch: main

2. Build (CodeBuild)
   - Backend: npm install, npm run build, npm test
   - Frontend: npm install, npm run build
   - Artifacts: S3

3. Deploy to Staging (CloudFormation)
   - Stack: taskmanager-staging
   - Change Set: Review & Execute

4. Manual Approval

5. Deploy to Prod (CloudFormation)
   - Stack: taskmanager-prod
   - Blue/Green deployment (Lambda Alias)

Artifacts S3: `taskmanager-artifacts`
```

---

### 10. Secrets & Env Vars

**AWS Secrets Manager**:
```
taskmanager/dev/db-credentials:
{
  "username": "admin",
  "password": "xxxxx",
  "host": "localhost"
}

taskmanager/prod/cognito-secret:
{
  "clientId": "xxx",
  "clientSecret": "xxx"
}
```

**Lambda Environment Variables**:
```
NODE_ENV=production
LOG_LEVEL=INFO
DYNAMODB_REGION=ap-northeast-1
DYNAMODB_TABLES_USERS=users-prod
DYNAMODB_TABLES_WORKSPACES=workspaces-prod
COGNITO_USERPOOL_ID=ap-northeast-1_xxxxx
COGNITO_CLIENT_ID=xxxxx
ENCRYPTION_KEY=<KMS ARN>
```

---

## セキュリティ設定

### VPC Security Groups

```
ALB SG:
  Inbound: 443 (HTTPS) from 0.0.0.0/0
  Outbound: 443 to App SG

App SG (Lambda):
  Inbound: 443 from ALB SG
  Outbound: 443 to Internet (SNS, SES)

DB SG (DynamoDB):
  Outbound: (N/A, VPC Endpoint)
```

### IAM Policies

```
LambdaExecutionRole:
  - dynamodb:GetItem, Query, PutItem, UpdateItem
  - s3:GetObject, PutObject
  - logs:CreateLogGroup, CreateLogStream, PutLogEvents
  - xray:PutTraceSegments
  - secretsmanager:GetSecretValue
  - kms:Decrypt

APIGatewayRole:
  - lambda:InvokeFunction

CloudFrontRole:
  - s3:GetObject (for OAI)
```

---

## デプロイ手順

### 初期セットアップ

1. AWS アカウント & IAM ユーザー作成
2. Route 53 ドメイン登録
3. ACM Certificate リクエスト
4. VPC, Subnet, IGW, NAT 設定
5. S3 buckets 作成
6. Cognito User Pool 設定

### IAC デプロイ

```bash
# CloudFormation スタック
aws cloudformation create-stack \
  --stack-name taskmanager-prod \
  --template-body file://main.yaml \
  --parameters ParameterKey=Environment,ParameterValue=prod

# または Terraform
terraform init
terraform workspace new prod
terraform apply -auto-approve
```

### 本番デプロイ

```bash
# GitHub Actions triggers
git push main:deploy --force
# -> CodePipeline -> Build -> Deploy to Staging -> Manual Approval -> Deploy to Prod
```

---

## 監視 & メンテナンス

### ダッシュボード

- CloudWatch Dashboard: API latency, error rates
- X-Ray Service Map
- Cost Optimization Report (Cost Explorer)

### バックアップ

- DynamoDB: PITR (35日, 自動)
- Daily Snapshots: 7日保持
- S3: Versioning + Lifecycle

### パッチ管理

- Lambda Runtime: 定期更新
- Dependencies: Dependabot + npm audit
- OS: AWS managed

---

## 費用見積もり (月額粗見積)

| サービス | 用途 | 概算費用 |
|---------|------|---------|
| Lambda | 500万 req/月, 512MB, 100ms avg | $50 |
| API Gateway | 500万 req/月 | $175 |
| DynamoDB | 100 GB, オンデマンド | $35 |
| S3 | 10 GB, 転送 5 GB | $5 |
| CloudFront | 5 GB 転送 | $4 |
| ElastiCache | cache.t3.medium, Multi-AZ | $50 |
| Cognito | 50K MAU | $0 |
| CloudWatch | Logs 20 GB, Metrics | $20 |
| NAT Gateway | 処理量 50 GB | $45 |
| Data Transfer | Cross-AZ 50 GB | $25 |
| **小計** | | ~**$410/月** |
| AWS Free Tier 割引 (初年度) | | -$100 |
| **合計** | | ~**$310/月** |

※ 実際のコストは使用量によって大きく変動します
※ オンデマンド → プロビジョニングキャパシティに変更で調整可能

---

## トラブルシューティング

### よくある問題

1. **Lambda Cold Start**
   - → Provisioned Concurrency 設定
   - → Lambda Layer 活用 (Node modules)

2. **DynamoDB Throttling**
   - → Auto Scaling 設定
   - → オンデマンド料金への切り替え

3. **API Latency**
   - → ElastiCache キャッシング
   - → Lambda Memory 増加
   - → X-Ray で詳細分析
