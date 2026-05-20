# AWS TaskManager

AWS サーバーレス構成で作ったパーソナルタスク管理アプリ。

## アーキテクチャ

```
ブラウザ
  │
  ├─ HTTPS ──► CloudFront ──► S3  (Vue 3 SPA)
  │
  ├─ REST ───► API Gateway ──► Lambda (Python)  ──► DynamoDB
  │                                              ──► Cognito
  │
  └─ WSS ────► API Gateway ──► Lambda (Python)  ──► DynamoDB (Connections)
                                                 ──► ElastiCache Redis

EventBridge Scheduler (毎時)
  └─► ECS Fargate (リマインダーワーカー) ──► DynamoDB
                                         ──► Discord Webhook
```

## 技術スタック

| 層 | 技術 |
|---|---|
| フロントエンド | Vue 3, TypeScript, Vite, Pinia, Vue Router |
| バックエンド | Python 3.12, AWS Lambda, SAM, AWS Lambda Powertools, Pydantic v2 |
| DB | DynamoDB (オンデマンド) |
| 認証 | Amazon Cognito（JWT検証は API Gateway が担当） |
| リアルタイム | API Gateway WebSocket + ElastiCache Redis |
| ホスティング | S3 + CloudFront (OAC) |
| リマインダー | ECS Fargate + EventBridge Scheduler |
| 通知 | アプリ内通知 + Discord Webhook |
| IaC | CloudFormation + AWS SAM |
| CI/CD | GitHub Actions (OIDC — 静的認証情報不要) |

## ディレクトリ構成

```
.
├── .github/workflows/deploy.yml   # CI/CD パイプライン
├── backend/
│   ├── sam-template.yaml          # SAM テンプレート (REST + WebSocket API)
│   ├── src/handlers/
│   │   ├── rest_api.py            # Lambda エントリポイント
│   │   ├── websocket.py           # WebSocket ハンドラ
│   │   ├── common.py              # 共通ヘルパー
│   │   └── routes/                # リソース別モジュール
│   │       ├── auth.py
│   │       ├── tasks.py
│   │       ├── workspaces.py
│   │       ├── members.py
│   │       ├── categories.py
│   │       ├── tags.py
│   │       ├── comments.py
│   │       ├── notifications.py
│   │       └── settings.py
│   └── tests/                     # pytest (moto で DynamoDB モック)
├── ecs-task/
│   ├── reminder.py                # リマインダーワーカー (EventBridge で毎時起動)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/                   # 型付き API クライアント + 型定義
│   │   ├── stores/                # Pinia ストア (auth, workspace, task, notification)
│   │   ├── composables/           # useWebSocket (指数バックオフ自動再接続)
│   │   ├── views/                 # ページコンポーネント
│   │   └── router/                # Vue Router (認証ガード付き)
│   └── ...
└── infrastructure/
    ├── iam.yaml                   # GitHub Actions OIDC ロール
    ├── base-infrastructure.yaml   # DynamoDB, Cognito, S3, CloudFront, VPC, ElastiCache
    ├── rest-api-role.yaml         # Lambda 実行ロール (REST)
    ├── websocket-role.yaml        # Lambda 実行ロール (WebSocket)
    └── ecs-reminder.yaml          # ECS クラスタ, タスク定義, EventBridge スケジュール
```

## 機能一覧

- **タスク** — 作成・更新・削除。ステータス / 優先度 / 期限 / リマインダー対応
- **サブタスク** — 階層構造。進捗バー表示
- **担当者** — ワークスペースメンバーをタスクにアサイン
- **カテゴリ & タグ** — カラー付きラベルで整理
- **コメント** — タスクごとのコメントスレッド
- **ワークスペース** — 複数ワークスペース対応。ロール制御 (owner / admin / member / viewer)
- **リアルタイム** — タスクの作成・更新・削除を WebSocket でプッシュ
- **リマインダー** — `reminderAt` を設定すると ECS ワーカーがアプリ内通知 + Discord 通知を送信（毎時チェック）
- **Discord** — ワークスペース単位の Webhook。通知イベントを個別に設定可能
- **アプリ内通知** — 既読・未読管理付き通知フィード（TTL 90日）
- **認証** — Cognito でサインアップ / ログイン / パスワードリセット（メール認証不要）

## ローカル開発

### バックエンド

```bash
cd backend
pip install -r requirements-dev.txt
pytest                      # 全テスト (moto が AWS をモック)
pytest tests/test_tasks.py  # ファイル指定
```

### フロントエンド

```bash
cd frontend
cp .env.example .env.local  # デプロイ後に API / WS エンドポイントを記入
npm install
npm run dev                 # Vite 開発サーバー → http://localhost:5173
npm run test:unit           # Vitest ユニットテスト
npm run type-check          # vue-tsc
npm run lint                # oxlint + ESLint
```

## 初回デプロイ

> 2回目以降は `main` への push で自動デプロイされる。

### 1. IAM ロールのブートストラップ（初回のみ・手動）

CI が動く前に GitHub Actions OIDC ロールが必要。手元から1回だけ実行：

```bash
aws cloudformation deploy \
  --region ap-northeast-1 \
  --template-file infrastructure/iam.yaml \
  --stack-name TaskManager-IAM \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides EnvironmentName=prod
```

### 2. GitHub Secrets の設定

| Secret | 内容 |
|---|---|
| `ACM_CERTIFICATE_ARN` | カスタムドメイン用 ACM 証明書 ARN (us-east-1) |
| `ROUTE53_HOSTED_ZONE_ID` | Route 53 ホストゾーン ID |

### 3. `main` に push

パイプラインのデプロイ順序：

```
IAM → REST API ロール → WebSocket ロール
  └─► ベースインフラ (DynamoDB, Cognito, S3, CloudFront, VPC)
        └─► バックエンド (SAM)        ─┐
        └─► ECS イメージビルド・プッシュ ├─► ECS リマインダースタック
        └─► フロントエンド (S3 sync)  ─┘
```

## CI/CD パイプライン

全ジョブで OIDC 認証（`aws-actions/configure-aws-credentials`）を使用。静的な AWS 認証情報は GitHub に保存しない。

フロントエンドのビルド時に `VITE_API_ENDPOINT` と `VITE_WS_ENDPOINT` を CloudFormation エクスポートから注入するため、`.env.local` はローカル開発専用。

## DynamoDB テーブル設計

| テーブル | PK | SK | 主な GSI |
|---|---|---|---|
| Users | `userId` | — | `EmailIdx` |
| Workspaces | `workspaceId` | — | — |
| WorkspaceMembers | `workspaceId` | `userId` | `UserMembershipIndex` |
| Tasks | `workspaceId` | `taskId` | `ParentIdIdx`（サブタスク用） |
| TaskAssignees | `taskId` | `userId` | `UserWorkspaceIdx` |
| TaskTags | `taskId` | `tagId` | — |
| Categories | `workspaceId` | `categoryId` | — |
| Tags | `workspaceId` | `tagId` | — |
| Comments | `taskId` | `commentId` | — |
| Notifications | `userId` | `notificationId` | — |
| DiscordSettings | `workspaceId` | — | — |
| Connections | `connectionId` | — | `UserIdIndex` |
