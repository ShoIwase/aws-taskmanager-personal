# AWS TaskManager - アーキテクチャ設計書【個人利用・最小コスト版】

**プロジェクト**: AWS ネイティブ タスクマネージャー  
**対象**: 個人利用 (本人のみ)  
**重視ポイント**: 最小コスト、学習目的 (ECS)  
**バージョン**: 2.0 (個人用カスタマイズ)  
**作成日**: 2026-04-04

---

## 1. 概要

次.js + Supabase ベースの既存タスクマネージャーを、**個人利用・最小コスト・学習重視**の方針で AWS ネイティブアーキテクチャで再構築します。

### 設計ポイント
- **最小コスト**: 月額 $7-15 目標
- **本番環境のみ**: dev/staging 廃止
- **学習機会**: ECS Fargate を導入
- **簡潔性**: WAF、KMS、X-Ray 廃止
- **Discord 通知**: SES の代わり、無料＆手軽

---

## 2. 全体アーキテクチャ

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
    ┌──────────▼──────────────────────┐
    │  CloudFront + S3                 │
    │  (OAC: Origin Access Control)    │
    │  ※ OAI ではなく OAC 使用        │
    └──────────┬──────────────────────┘
               │
    ┌──────────▼──────────────────────┐
    │  API Gateway (REST)              │
    │  - Rate Limit: 低め              │
    │  - WAF: 廃止 (個人利用)         │
    └──┬──────────────────┬────────────┘
       │                  │
  ┌────▼──────────┐  ┌────▼──────────────┐
  │  Lambda       │  │  Lambda            │
  │ (Python 3.12)│  │ (WebSocket, Python)│
  │ - REST API   │  │ - 接続管理         │
  └────┬──────────┘  └────┬───────────────┘
       │                  │
       │   ┌──────────────┴───────┐
       │   │                      │
   ┌───▼──────────────┐    ┌──────▼────────┐
   │  DynamoDB        │    │  ElastiCache  │
   │  (On-demand)     │    │  (Redis)      │
   │  - 無制限スケール │    │  - WS接続管理│
   └──────────────────┘    └───────────────┘

┌────────────────────────────────────────┐
│  非同期処理・スケジューリング          │
├────────────────────────────────────────┤
│ - EventBridge (cron: 毎時実行)         │
│   ↓                                    │
│ - **ECS Fargate (Python)**             │ ← 学習用
│   ├── リマインダータスク検出           │
│   ├── 期限切れ判定                     │
│   └── Discord Webhook 処理             │
│                                        │
│ - Discord 通知                         │
│   (SES/SNS 廃止、無料枠)               │
└────────────────────────────────────────┘

┌────────────────────────────────────────┐
│  認証・セキュリティ                    │
├────────────────────────────────────────┤
│ - Cognito (基本認証)                   │
│ - OAC (OAI ではなく)                  │
│ - MFA: 有効化推奨                      │
│ - KMS: 不要 (SSE-S3 で十分)           │
│ - WAF: 廃止 (個人利用)                │
└────────────────────────────────────────┘

┌────────────────────────────────────────┐
│  監視・ログ                            │
├────────────────────────────────────────┤
│ - CloudWatch Logs (最小限)             │
│ - CloudWatch Metrics (基本的なもの)    │
│ - X-Ray: 廃止 (コスト削減)            │
└────────────────────────────────────────┘
```

---

## 3. 技術スタック

| レイヤー | 採用技術 | 理由・備考 |
|---------|--------|-----------|
| **フロントエンド** | Vue 3 + Vite | React より軽量 (バンドル 35KB) |
| スタイリング | Tailwind CSS v4 | ユーティリティファースト |
| 状態管理 | Zustand / Pinia | 軽量、シンプル |
| HTTP | TanStack Query v5 | キャッシング、同期管理 |
| フォーム | Vuelidate | Vue ネイティブ |
| **バックエンド** | Lambda (Python 3.12) | TypeScript ではなく Python ← SnapStart 将来対応の可能性 |
| WebSocket | Lambda (Python 3.12) | REST + WS 統合 |
| **非同期処理** | ECS Fargate (Python) | ← **学習用** (バッチ、長時間処理) |
| **DB** | DynamoDB (On-demand) | スケーラビリティ、最小コスト |
| **キャッシング** | ElastiCache (Redis) | リアルタイム接続管理 |
| **認証** | Amazon Cognito | メール検証、基本 MFA |
| **通知** | Discord Webhook | 無料、リアルタイム、低開発コスト |
| **ホスティング** | CloudFront + S3 (OAC) | 分散配信、セキュア |
| **デプロイ** | GitHub Actions + SAM | IaC 自動化 |
| **環境** | **本番のみ** | 個人利用のため |

---

## 4. コンポーネント詳細

### 4.1 フロントエンド (Vue 3 + Vite)

```
src/
├── pages/
│   ├── Dashboard.vue
│   ├── Workspaces.vue
│   ├── Tasks.vue
│   ├── Login.vue
│   └── Settings.vue
├── components/
│   ├── TaskCard.vue
│   ├── TaskForm.vue
│   ├── TaskDetail.vue
│   ├── Header.vue
│   └── Sidebar.vue
├── stores/
│   ├── useAuthStore.ts (Pinia)
│   ├── useTaskStore.ts
│   └── useUIStore.ts
├── services/
│   ├── api.ts (TanStack Query)
│   ├── websocket.ts
│   └── auth.ts (Cognito)
├── types/
│   ├── api.ts
│   └── domain.ts
└── App.vue
```

**ビルド**: `vite build`  
**デプロイ**: S3 → CloudFront  
**バンドルサイズ**: 目標 < 200KB (gzip)

---

### 4.2 バックエンド API (Lambda + Python)

**REST API** (API Gateway + Lambda):
```
POST   /auth/login
GET    /auth/me
GET    /workspaces
POST   /workspaces
GET/PUT /workspaces/{id}
GET/POST /workspaces/{id}/tasks
GET/PUT /workspaces/{id}/tasks/{id}
POST   /workspaces/{id}/tasks/{id}/comments
```

**WebSocket** (API Gateway + Lambda):
```
- Connect → 接続記録 (ElastiCache)
- Disconnect → クリーンアップ
- Subscribe to workspace → イベント配信
```

**言語**: Python 3.12  
**フレームワーク**: AWS Lambda Web Adapter (Flask/FastAPI compat)  
**ランタイム**: Python 3.12  
※ **SnapStart 非対応** (Java/C# のみ対応)

---

### 4.3 非同期処理 (ECS Fargate + Python) ← **学習用**

**用途**: リマインダー実行、バッチ処理

```python
# ecs-task-reminder-checker/
├── main.py (エントリポイント)
├── requirements.txt
│   ├── boto3 (AWS SDK)
│   ├── aiohttp (async HTTP)
│   └── python-discord (Webhook)
├── services/
│   ├── dynamodb.py
│   ├── discord_notifier.py
│   └── reminder_service.py
└── Dockerfile
```

**実行フロー**:
1. EventBridge cron (毎時実行)
2. ECS Fargate タスク起動 (1-2分)
3. DynamoDB 検索 (期限切りタスク)
4. Discord Webhook POST
5. タスク終了

**コスト**: 約 $5-10/月 (1時間/日 × 30日 × 0.01296/時間)

---

### 4.4 データベース (DynamoDB)

**テーブル 1: users**
- PK: `userId` (UUID)
- Attributes: email, displayName, avatar, timezone, createdAt
- GSI: email-idx (ユーザー検索)

**テーブル 2: workspaces**
- PK: `workspaceId`, SK: `metadata`
- Attributes: name, ownerId, members[], settings
- GSI: ownerId-createdAt

**テーブル 3: tasks**
- PK: `workspaceId`, SK: `taskId`
- Attributes: title, status, priority, dueDate, assignedTo, ...
- GSI: 
  - workspaceId-status
  - workspaceId-dueDate
  - workspaceId-assignedTo

**テーブル 4: comments**
- PK: `taskId`, SK: `commentId`
- Attributes: content, authorId, createdAt

**テーブル 5: notifications** (TTL あり)
- PK: `userId`, SK: `notificationId`
- Attributes: type, taskId, title, message, read, createdAt
- TTL: expiresAt (30日)

**キャパシティ**:
- 全テーブル: **On-demand** (予測不可能な負荷に対応、スケーリング自動)
- RCU/WCU: 無制限 (使用量に応じた課金)

---

### 4.5 リアルタイム (WebSocket + ElastiCache)

**接続管理** (Redis):
```
connections:{connectionId} → {userId, workspaceId, joinedAt}
workspace:{workspaceId}:connections → [connectionId, ...]
```

**イベント配信**:
```json
{
  "type": "task:created",
  "workspaceId": "ws-123",
  "data": { "taskId": "task-001", "title": "New task" }
}
```

---

### 4.6 認証 (Amazon Cognito)

**ユーザープール**: TaskManager-pool
- ユーザー登録、ログイン
- Email 検証
- MFA (TOTP) オプション
- パスワード最小要件

**API Gateway Authorizer**: Cognito 統合
- JWT validation
- スコープ管理

---

### 4.7 通知 (Discord Webhook)

**設定**:
1. ユーザーが Discord サーバー作成
2. Webhook URL を TaskManager に設定 (Settings ページ)
3. ECS タスク実行時に POST

**メッセージ例**:
```
🔔 リマインダー
タスク: Design landing page
期限: 2026-04-05 18:00
優先度: 🔴 High
```

**コスト**: $0 (無料!)

---

## 5. デプロイメント

### 環境構成
- **本番のみ** (個人利用)
- ローカル開発: `sam local start-api`, `docker-compose` など

### デプロイフロー

```
Git push main
    ↓
GitHub Actions
    ├── build: pnpm install, npm run build (frontend)
    ├── build: sam build (Lambda)
    ├── build: docker build (ECS)
    ├── test: vitest, pytest
    └── deploy:
        ├── S3 sync (frontend)
        ├── CloudFront invalidate
        ├── sam deploy (Lambda)
        └── ECR push + ECS update
```

### IaC (CloudFormation)

```yaml
Resources:
  # API Gateway
  ResponseURL: ...
  
  # Lambda
  RestApiFunction:
    Runtime: python3.12
  
  WebSocketFunction:
    Runtime: python3.12
  
  # DynamoDB
  UsersTable:
    BillingMode: PAY_PER_REQUEST
  
  # ECS
  ECSCluster:
  ECSTaskDefinition:
    Image: ECR URL
  
  # S3 + CloudFront (OAC)
  S3Bucket:
  CloudFrontDistribution:
    OriginAccessControl: OAC (not OAI)
```

---

## 6. セキュリティ

### 認証・認可
- Cognito User Pool (Email + Password)
- JWT tokens (API Gateway Authorizer)
- MFA (オプション)

### 通信
- TLS 1.2+ (全通信)
- CloudFront HTTPS
- API Gateway HTTPS

### ストレージ暗号化
- S3: SSE-S3 (デフォルト、KMS 不要)
- DynamoDB: SSE-S3 (デフォルト)
- ※ KMS: 廃止 (個人利用のため)

### オブジェクト保護
- S3: **OAC (Origin Access Control)** 使用
  - パブリックアクセス完全ブロック
  - CloudFront 経由のみアクセス可

### WAF & 監視
- **WAF: 廃止** (個人利用、コスト削減)
- CloudWatch Logs: 基本的なログのみ
- CloudWatch Metrics: API 異常検知程度

---

## 7. コスト見積もり (月額)

### 月額コスト内訳

| サービス | 用途 | 使用量 | 単価 | 月額 |
|---------|------|--------|------|------|
| **Lambda (REST)** | API 実行 | 10K req/月 | $0.0000002/req | <$1 |
| **API Gateway** | REST | 10K req/月 | $0.35/M req | <$1 |
| **Lambda (WebSocket)** | 接続管理 | 10K req/月 | 同上 | <$1 |
| **DynamoDB** | On-demand | 1 GB, 50K RCU, 10K WCU | 従量課金 | ~$2 |
| **S3** | 静的資産 | 100 MB | $0.023/GB | <$0.01 |
| **CloudFront** | 配信 | 500 MB/月 | $0.085/GB | <$0.05 |
| **ElastiCache** | Redis | - | **廃止** | $0 |
| **ECS Fargate** | リマインダー | 1h/日 | $0.01296/時間 | ~$10 |
| **EventBridge** | Cron ルール | 1 ルール | /M req 単位 | <$1 |
| **Cognito** | 1 ユーザー | - | 無料枠 | $0 |
| **CloudWatch Logs** | ログ保存 | 1-5 GB/月 | $0.50/GB | $0.50 |
| ---| --- | --- | **合計** | **~$14/月** |

### コスト削減ポイント

✅ **廃止したもの**:
- ElastiCache → Lambda で接続管理 (-$15-30/月)
- KMS 暗号化 → SSE-S3 デフォルト (-$1/月)
- WAF → 廃止 (-$5/月)
- Secrets Manager → 環境変数 & Lambda実行ロール (-$0.40/月)
- X-Ray → 廃止 (-$1/月)
- dev/staging 環境 → 本番のみ (~-$620/月!)

✅ **AWS Free Tier (初年度)**:
- Lambda: 100万 req/月 無料
- DynamoDB: 25 GB 無料
- S3: 5 GB 無料
- CloudFront: 無料枠あり
→ **初年度は ~$0-5/月**

### Free Tier 後の見積もり
- 個人利用なので: **$10-15/月** (永続)

---

## 8. ECS Fargate を使う理由 (学習)

既存の Lambda だけでも実装可能ですが、**学習目的**で ECS を導入:

1. **コンテナ の基礎学習**
   - Docker Dockerfile 作成
   - イメージビルド & ECR 登録

2. **ECS タスク定義**
   - CPU/メモリ設定
   - 環境変数、ロールマッピング

3. **EventBridge トリガー**
   - Cron ぶり出し
   - IAM ロール統合

4. **本番対応の非同期処理**
   - Lambda よりも制御性高い
   - 長時間実行可能 (最大 15分)
   - スケール:自動

**代替**: ECS なしで Lambda のみという選択肢も
```python
# Lambda で直接実装
def reminder_handler(event, context):
    # DynamoDB 検索
    # Discord 通知
    return {"statusCode": 200}
```

---

## 9. リスク & 対策

| リスク | 対策 |
|--------|------|
| Lambda コールドスタート | Python は軽量。実際には不問題ない |
| DynamoDB スロットリング | On-demand なので無制限スケール |
| WebSocket 接続タイムアウト | 2 時間タイムアウト、再接続ロジック |
| ファイルアップロード | S3 直接アップロード、Lambda presigned URL |
| SECRET 漏洩 | AWS Secrets Manager or 環境変数 (IAM 保護) |
| 予期しないコスト爆発 | Budget Alert 設定、Cost Explorer 監視2日も 1 回確認) |
| ECS 起動遅延 | EventBridge 1 時間前に前倒し (BUFFER 気味) |

---

## 10. 実装タイムライン

| 期間 | タスク | 備考 |
|------|--------|------|
| Week 1 | **インフラ**: CloudFormation, IAM, S3/CloudFront OAC | 1人 × 1週間 |
| Week 2-3 | **バックエンド**: Lambda REST API, 認証, DB | 1人 × 2週間 |
| Week 3-4 | **フロントエンド**: Vue 3 UI 構築 | 1人 × 2週間 |
| Week 5 | **非同期**: ECS + Discord 統合 | 1人 × 1週間 |
| Week 5-6 | **テスト & デプロイ** | 1人 × 1-2週間 |
| **合計** | | **6週間** (個人) |

---

## 11. 次のステップ

✅ **アーキテクチャ設計**: 完了 ← 今ここ

📝 **次のドキュメント**:
- [ ] DynamoDB 詳細設計
- [ ] REST API 仕様書
- [ ] 環境セットアップガイド (SAM, Docker など)
- [ ] CI/CD パイプライン設定

🚀 **開発開始**:
1. AWS account セットアップ
2. SAM project init
3. ローカル開発環境構築

---

## 付録: OAC vs OAI

| 機能 | OAI | OAC |
|------|-----|-----|
| **推奨度** | 廃止予定 | ✅ **推奨** (2024年) |
| S3 バケットポリシー | IP ベース | Identity ベース |
| セキュリティ | 基本的 | 高い |
| 設定手順 | シンプル | やや複雑 |
| 対応 CloudFront | 一部 | すべて |

**OAC 採用の理由**: より安全な Identity ベース認証

```yaml
# CloudFormation (OAC)
CloudFrontDistribution:
  DistributionConfig:
    Origins:
      - S3OriginConfig:
          OriginAccessControl: arn:aws:cloudfront::...
```

---

## 参考資料

- [AWS Lambda Python 3.12](https://docs.aws.amazon.com/lambda/latest/dg/python-handler.html)
- [DynamoDB On-Demand](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/on-demand-pricing.html)
- [API Gateway WebSocket](https://docs.aws.amazon.com/apigateway/latest/developerguide/websocket-api.html)
- [ECS Fargate](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/launch_types.html)
- [CloudFront OAC](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html)
- [Discord Webhooks](https://discord.com/developers/docs/resources/webhook)
