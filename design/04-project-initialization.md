# AWS TaskManager - プロジェクト初期化ガイド

## リポジトリ構成案

```
aws-taskmanager/
├── .github/
│   ├── workflows/
│   │   ├── ci.yml
│   │   ├── deploy-staging.yml
│   │   ├── deploy-prod.yml
│   │   └── security-scan.yml
│   └── ISSUE_TEMPLATE/
├── .devcontainer/               # Dev Container
│   ├── devcontainer.json
│   └── Dockerfile
├── docs/                        # ドキュメント
│   ├── 00-architecture.md       (✓ 設計書)
│   ├── 01-database-design.md    (✓ DB設計)
│   ├── 02-api-specification.md  (✓ API仕様)
│   ├── 03-infrastructure-design.md (✓ インフラ設計)
│   ├── 04-deployment-guide.md   (TODO)
│   └── 05-runbook.md            (TODO)
│
├── infrastructure/              # IaC (CloudFormation / Terraform)
│   ├── cloudformation/
│   │   ├── main.yaml            (エントリポイント)
│   │   ├── vpc.yaml
│   │   ├── api-gateway.yaml
│   │   ├── lambda.yaml
│   │   ├── dynamodb.yaml
│   │   ├── cognito.yaml
│   │   ├── s3-cloudfront.yaml
│   │   └── monitoring.yaml
│   ├── terraform/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   ├── outputs.tf
│   │   ├── modules/
│   │   │   ├── vpc/
│   │   │   ├── lambda/
│   │   │   ├── dynamodb/
│   │   │   └── cognito/
│   │   └── environments/
│   │       ├── dev.tfvars
│   │       ├── staging.tfvars
│   │       └── prod.tfvars
│   ├── parameters/
│   │   ├── dev.json
│   │   ├── staging.json
│   │   └── prod.json
│   └── README.md
│
├── backend/                     # バックエンド (Node.js + Lambda)
│   ├── src/
│   │   ├── handlers/
│   │   │   ├── auth/
│   │   │   │   ├── signup.ts
│   │   │   │   ├── login.ts
│   │   │   │   └── refresh.ts
│   │   │   ├── workspaces/
│   │   │   │   ├── list.ts
│   │   │   │   ├── create.ts
│   │   │   │   ├── get.ts
│   │   │   │   ├── update.ts
│   │   │   │   └── delete.ts
│   │   │   ├── tasks/
│   │   │   │   ├── list.ts
│   │   │   │   ├── create.ts
│   │   │   │   ├── get.ts
│   │   │   │   ├── update.ts
│   │   │   │   └── delete.ts
│   │   │   ├── comments/
│   │   │   ├── notifications/
│   │   │   └── health.ts
│   │   ├── websocket/
│   │   │   ├── handlers/
│   │   │   │   ├── connect.ts
│   │   │   │   ├── disconnect.ts
│   │   │   │   └── message.ts
│   │   │   └── services/
│   │   │       └── ConnectionManager.ts
│   │   ├── services/
│   │   │   ├── TaskService.ts
│   │   │   ├── WorkspaceService.ts
│   │   │   ├── AuthService.ts
│   │   │   ├── NotificationService.ts
│   │   │   └── UserService.ts
│   │   ├── models/
│   │   │   ├── index.ts
│   │   │   ├── Task.ts
│   │   │   ├── Workspace.ts
│   │   │   ├── User.ts
│   │   │   └── Comment.ts
│   │   ├── middleware/
│   │   │   ├── auth.ts
│   │   │   ├── errorHandler.ts
│   │   │   ├── logger.ts
│   │   │   └── validator.ts
│   │   ├── utils/
│   │   │   ├── dynamodb.ts
│   │   │   ├── s3.ts
│   │   │   ├── cognito.ts
│   │   │   ├── validators.ts
│   │   │   ├── formatters.ts
│   │   │   └── errors.ts
│   │   ├── constants/
│   │   │   ├── enums.ts
│   │   │   ├── messages.ts
│   │   │   └── config.ts
│   │   └── lambda.ts             (エントリポイント)
│   ├── schedule/
│   │   ├── reminder-checker.ts
│   │   └── notification-cleaner.ts
│   ├── tests/
│   │   ├── unit/
│   │   ├── integration/
│   │   └── fixtures/
│   ├── .env.example
│   ├── package.json
│   ├── tsconfig.json
│   ├── jest.config.js
│   ├── serverless.yml
│   ├── Makefile
│   └── README.md
│
├── frontend/                    # フロントエンド (React + Vite)
│   ├── src/
│   │   ├── pages/
│   │   │   ├── Dashboard.tsx
│   │   │   ├── Workspaces.tsx
│   │   │   ├── Tasks.tsx
│   │   │   ├── Login.tsx
│   │   │   └── Settings.tsx
│   │   ├── components/
│   │   │   ├── layout/
│   │   │   │   ├── Header.tsx
│   │   │   │   ├── Sidebar.tsx
│   │   │   │   └── Footer.tsx
│   │   │   ├── task/
│   │   │   │   ├── TaskCard.tsx
│   │   │   │   ├── TaskForm.tsx
│   │   │   │   └── TaskDetail.tsx
│   │   │   ├── workspace/
│   │   │   ├── auth/
│   │   │   └── common/
│   │   ├── hooks/
│   │   │   ├── useTasks.ts
│   │   │   ├── useWorkspaces.ts
│   │   │   ├── useAuth.ts
│   │   │   └── useNotification.ts
│   │   ├── services/
│   │   │   ├── api.ts
│   │   │   ├── websocket.ts
│   │   │   └── auth.ts
│   │   ├── stores/
│   │   │   ├── useAuthStore.ts
│   │   │   ├── useTaskStore.ts
│   │   │   └── useUIStore.ts
│   │   ├── types/
│   │   │   ├── index.ts
│   │   │   ├── api.ts
│   │   │   └── domain.ts
│   │   ├── styles/
│   │   │   ├── globals.css
│   │   │   └── variables.css
│   │   ├── utils/
│   │   │   ├── date.ts
│   │   │   ├── format.ts
│   │   │   └── validation.ts
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── tests/
│   │   ├── unit/
│   │   ├── integration/
│   │   └── e2e/
│   ├── public/
│   ├── .env.example
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── package.json
│   ├── vitest.config.ts
│   ├── playwright.config.ts
│   └── README.md
│
├── scripts/                     # デプロイ・運用スクリプト
│   ├── deploy.sh
│   ├── teardown.sh
│   ├── health-check.sh
│   ├── db-migrate.sh
│   ├── local-dev.sh             (ローカル環境セットアップ)
│   └── generate-reports.sh
│
├── .env.example
├── .gitignore
├── .prettierrc.json
├── .eslintrc.json
├── .commitlintrc.json
├── tsconfig.base.json           (共有 TypeScript 設定)
├── package.json                 (Monorepo root)
├── pnpm-workspace.yaml          (pnpm workspace)
├── README.md                    (プロジェクト概要)
├── CONTRIBUTING.md              (貢献ガイド)
├── SECURITY.md                  (セキュリティ方針)
└── LICENSE
```

---

## 初期セットアップ手順

### 1. リポジトリ作成

```bash
# リポジトリクローン
git clone https://github.com/yourorg/aws-taskmanager.git
cd aws-taskmanager

# ブランチ戦略
git checkout -b develop
```

### 2. 開発環境セットアップ

**前提条件**:
- Node.js 20+
- pnpm 9+
- Docker (オプション)
- AWS CLI v2+
- Terraform / CloudFormation

**セットアップ**:
```bash
# 依存関係インストール
pnpm install

# 環境変数設定
cp .env.example .env.local
# .env.local を編集

# ローカル開発環境起動
./scripts/local-dev.sh

# テスト実行
pnpm test
pnpm test:coverage
```

### 3. AWS アカウントセットアップ

```bash
# AWS CLI 認証
aws configure --profile taskmanager-dev

# AWS アカウント作成
# - Root Account (MFA有効)
# - Development IAM User
# - Staging IAM User
# - Production IAM User (MFA)

# Budget Alert 設定
aws budgets create-budget \
  --account-id 123456789 \
  --budget file://budget.json
```

### 4. インフラストラクチャ初期化 (dev環境)

```bash
# CloudFormation
cd infrastructure/cloudformation
aws cloudformation create-stack \
  --stack-name taskmanager-dev \
  --template-body file://main.yaml \
  --parameters file://dev.json \
  --capabilities CAPABILITY_NAMED_IAM

# または Terraform
cd infrastructure/terraform
terraform workspace new dev
terraform apply -var-file=environments/dev.tfvars
```

### 5. Cognito User Pool セットアップ

```bash
# 管理コンソール から:
1. User Pool 作成 (Cognito)
2. App Client 作成
3. Domain 設定
4. Social Sign-in 統合 (Google, GitHub)
5. Email Provider 設定 (SES)
```

### 6. デプロイ準備

```bash
# GitHub リポジトリ接続
git remote add origin https://github.com/yourorg/aws-taskmanager

# Secrets 設定
gh secret set AWS_ACCESS_KEY_ID
gh secret set AWS_SECRET_ACCESS_KEY
gh secret set TERRAFORM_API_TOKEN

# Protection Rules 設定
# - main ブランチ: PR + Code Review 必須
# - deploy ブランチ: 管理者承認必須
```

---

## 実装タイムライン

### Phase 0: 設計 (完了)
- [x] アーキテクチャ設計書
- [x] DB 詳細設計
- [x] API 仕様書
- [x] インフラ設計書
- [x] セキュリティ方針

**所要時間**: 1-2 週間  
**チーム**: アーキテクト + シニアエンジニア

---

### Phase 1: インフラストラクチャ構築 (2-3 週間)

#### Week 1-2: Core Infrastructure
- [ ] AWS Account & Networking
  - [ ] VPC, Subnets, Route Tables
  - [ ] Security Groups, NACLs
  - [ ] NAT Gateway, Endpoints

- [ ] IAM & Secrets
  - [ ] IAM Roles & Policies
  - [ ] Secrets Manager
  - [ ] KMS Keys

- [ ] CloudFormation テンプレート作成
  - [ ] VPC Stack
  - [ ] IAM Stack
  - [ ] Monitoring Stack

#### Week 2-3: Services Setup
- [ ] Cognito User Pool
- [ ] DynamoDB Tables
- [ ] S3 Buckets
- [ ] CloudFront Distribution
- [ ] API Gateway (REST + WebSocket)

**成果物**: 
- CloudFormation / Terraform コード
- 環境間パラメータ
- デプロイガイド

**RACI**: リード: DevOps / インフラエンジニア

---

### Phase 2: バックエンド実装 (3-4 週間)

#### Week 1: Foundation
- [ ] Lambda プロジェクトセットアップ
- [ ] TypeScript 設定
- [ ] DynamoDB クライアント実装
- [ ] エラーハンドリング & ロギング
- [ ] 基本テストフレームワーク

#### Week 2: Authentication
- [ ] Cognito 統合
- [ ] JWT Validation Middleware
- [ ] ユーザー登録/ログイン
- [ ] Token Refresh
- [ ] OAuth2 (Google, GitHub)

#### Week 3: Core APIs
- [ ] Workspace CRUD
- [ ] Task CRUD
- [ ] Task Filtering & Search
- [ ] Comment Management
- [ ] ページネーション & キャッシング

#### Week 4: Real-time & Async
- [ ] WebSocket コネクション管理
- [ ] リアルタイムイベント発行
- [ ] リマインダー Lambda
- [ ] 通知生成ロジック

**成果物**:
- Lambda 関数 (REST API)
- Lambda 関数 (WebSocket)
- Lambda 関数 (Scheduled Tasks)
- Unit/Integration テスト
- API ドキュメント (Swagger)

**RACI**: リード: バックエンドエンジニア

---

### Phase 3: フロントエンド実装 (3-4 週間)

#### Week 1: Foundation
- [ ] React + Vite プロジェクトセットアップ
- [ ] Routing (React Router)
- [ ] State Management (Zustand)
- [ ] API Client (Axios + React Query)
- [ ] 基本コンポーネント設計

#### Week 2: Authentication & Layout
- [ ] Login/Signup Page
- [ ] Cognito 統合
- [ ] Protected Routes
- [ ] Main Layout (Header, Sidebar)
- [ ] Navigation

#### Week 3: Core Features
- [ ] Workspace List & Detail
- [ ] Task List (with Filters)
- [ ] Task Detail & Edit
- [ ] Comment System
- [ ] Notifications UI

#### Week 4: Real-time & Polish
- [ ] WebSocket 接続 (リアルタイム更新)
- [ ] Optimistic Updates
- [ ] Offline Support (Service Worker)
- [ ] Error Boundaries
- [ ] Loading States

**成果物**:
- React コンポーネント
- E2E テスト (Playwright)
- Storybook ドキュメント
- Lighthouse スコア 90+

**RACI**: リード: フロントエンドエンジニア

---

### Phase 4: テスト & QA (2 週間)

- [ ] Unit Test Coverage 80%+
- [ ] Integration テスト
- [ ] E2E テスト (主要フロー)
- [ ] Performance テスト (負荷試験)
- [ ] セキュリティ診断 (OWASP)
- [ ] UAT (User Acceptance Test)

**成果物**:
- テストレポート
- セキュリティ診断結果
- パフォーマンス指標

**RACI**: リード: QA/テストエンジニア

---

### Phase 5: Staging & Production準備 (1-2 週間)

- [ ] CD/CI パイプライン最終化
- [ ] Staging デプロイ
- [ ] 本番環境セットアップ
- [ ] 監視・アラート最終化
- [ ] Runbook 作成
- [ ] On-Call ローテーション

**成果物**:
- CI/CD パイプライン
- Runbook & Playbook
- On-Call ドキュメント

**RACI**: リード: DevOps + SRE

---

### Phase 6: 本番リリース (1週間)

- [ ] Canary Deployment
- [ ] モニタリング & アラート確認
- [ ] ホットフィックス対応体制
- [ ] 正式リリース

---

## チーム構成 (推奨)

| 職種 | 人数 | 責務 |
|------|------|------|
| プロダクトマネージャー | 1 | 要件・優先度管理 |
| アーキテクト | 1 | 全体設計・プロトコル決定 |
| バックエンドエンジニア | 2-3 | Lambda, API, DB |
| フロントエンドエンジニア | 2 | UI/UX, React |
| DevOps / インフラ | 1-2 | AWS, CI/CD |
| QA / テスト | 1 | テスト戦略・実行 |

**合計**: 8-10 名

---

## 成功指標

| 項目 | 目標 |
|------|------|
| テストカバレッジ | 80%+ |
| API レスポンス時間 | p99 < 500ms |
| Uptime | 99.9% |
| セキュリティスキャン | 0 Critical |
| デプロイ成功率 | 99%+ |
| ユーザー満足度 | NPS 70+ |

---

## リスク & 対策

| リスク | 対策 |
|--------|------|
| スコープ蛇足 | Sprint planning 下決定, MoSCoW方法論 |
| パフォーマンス問題 | 早期ベンチマーク, X-Ray 分析 |
| セキュリティ脆弱性 | 定期診断, Code Review |
| コスト爆発 | Budget Alert, 使用量監視 |
| チーム疲労 | Sustainable pace, 十分な テスト自動化 |

---

## 次のアクション

1. **デザイン承認**: ステークホルダーレビュー
2. **ツール確認**: AWS, Terraform, GitHub Actions
3. **チーム編成**: 役割分担・スケジュール
4. **リポジトリ初期化**: GitHub Org 作成, テンプレート
5. **Week 1 スプリント計画**: Sprint 0 (セットアップ)
