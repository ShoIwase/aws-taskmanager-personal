# AWS TaskManager - 設計ドキュメント【個人利用・最小コスト版】

AWS ネイティブアーキテクチャで新規に構築する **個人利用** TaskManager アプリケーション用の設計ドキュメント群です。

---

## 📄 ドキュメント

### 個人利用版設計 ✅

**個人利用・最小コスト・学習重視** の設計です。

#### [00-architecture-personal.md](00-architecture-personal.md) - 全体アーキテクチャ設計

**内容**:
- 個人利用に最適化されたシステム設計
- Vue 3 + Python Lambda + ECS Fargate 構成
- 月額 $7-15 の最小コスト見積もり
- OAC (OAI ではなく) による CloudFront 配信
- Discord 通知 (SES 廃止)
- 本番環境のみ (dev/staging 廃止)
- ECS Fargate を学習用途で導入

**対象**:
- 個人利用を想定されている方
- 最小コストで AWS を学習したい方
- ECS、Lambda、DynamoDB を実装する方

---

#### [02-api-specification-personal.md](02-api-specification-personal.md) - REST & WebSocket API 仕様

**内容**:
- 認証 (Cognito)
- ワークスペース、タスク、コメント API
- WebSocket リアルタイム通信
- Django/Flask 実装例
- curl テスト例
- Vue.js フロントエンド統合例

---

#### [05-iac-strategy.md](05-iac-strategy.md) - IaC 戦略ガイド

**内容**:
- **SAM (Serverless Application Model)** vs CloudFormation 使い分け
- SAM テンプレート詳細
- CloudFormation テンプレート詳細
- スタック間連携 (Exports/Imports)
- デプロイフロー (Step 1-3)
- GitHub Actions パイプライン
- 利点・注意点

**対象**:
- インフラストラクチャ構築を担当される方
- IaC 学習を含めたい方
- AWS SAM の使い方を理解したい方

---

## 🎯 個人利用版の主要な変更点

### ❌ 廃止・削減したもの

| 項目 | 理由 |
|------|------|
| React → **Vue 3** | バンドルサイズ: 600KB → 35KB |
| TypeScript → **Python** | ECS 学習、将来的な SnapStart 対応可能性 |
| dev/staging環境 | 本番のみで個人利用 |
| ElastiCache (Redis) | Lambda で接続管理可能 |
| SES + SNS | Discord Webhook で無料化 |
| WAF | 個人利用、セキュリティリスク低い |
| X-Ray | 監視最小化、コスト削減 |
| KMS 暗号化 | SSE-S3 デフォルトで十分 |
| OAI | → **OAC** (より安全) |

### ✅ 追加・重視したもの

| 項目 | 理由 |
|------|------|
| **ECS Fargate** | 学習機会、バッチ処理、長時間実行可能 |
| **Discord Webhook** | メール制約なし、無料、リアルタイム |
| **OAC** (CloudFront) | 2024年推奨、セキュリティ向上 |
| **On-demand DynamoDB** | スケーリング自動、予測不可能な負荷対応 |
| **GitHub Actions** | CI/CD 自動化 |

---

## 💰 月額コスト比較

### エンタープライズ版（元設計）
- 環境: dev, staging, prod (3環境)
- コスト: **$310-410/月**

### 個人利用版（新設計） ← **本設計**
- 環境: 本番のみ
- 月額コスト: **$7-15/月**
- AWS Free Tier 初年度: **$0-5/月**
- **削減率: 95-98%**

---

## 🏗️ 推奨リポジトリ構成

```
aws-taskmanager-personal/
├── backend/                   # Lambda (Python)
│   ├── src/
│   │   ├── handlers/          # API Gateway handlers
│   │   ├── services/          # DynamoDB, Cognito
│   │   └── utils/
│   ├── requirements.txt
│   ├── sam-template.yaml      # SAM template
│   └── Makefile
│
├── ecs-task/                  # ECS Fargate (Python)
│   ├── main.py                # リマインダー実行
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .dockerignore
│
├── frontend/                  # Vue 3 + Vite
│   ├── src/
│   │   ├── pages/
│   │   ├── components/
│   │   ├── services/          # API client
│   │   └── stores/            # Pinia/Zustand
│   ├── package.json
│   ├── vite.config.ts
│   └── tsconfig.json
│
├── infrastructure/            # CloudFormation (全体インフラ)
│   ├── base.yaml              # S3, CloudFront OAC, DynamoDB, Cognito, IAM
│   ├── parameters-prod.json   # 本番パラメータ
│   └── outputs.yaml           # エクスポート出力
│
├── .github/
│   └── workflows/
│       ├── deploy.yml
│       └── test.yml
│
├── docs/
│   ├── 00-architecture-personal.md    ✓ このファイル
│   ├── 02-api-specification-personal.md
│   ├── SETUP.md                       # セットアップガイド
│   └── DEPLOYMENT.md
│
└── README.md
```

---

## 🚀 実装ロードマップ

### Week 1: インフラ構築
- [x] 設計ドキュメント作成 ← **今ここ**
- [ ] SAM テンプレート作成 (backend/sam-template.yaml)
- [ ] CloudFormation テンプレート作成 (infrastructure/base.yaml)
- [ ] IAM ロール・ポリシー設定
- [ ] S3 / CloudFront (OAC) 設定
- [ ] DynamoDB テーブル定義
- [ ] Cognito User Pool セットアップ

### Week 2-3: バックエンド
- [ ] SAM project 初期化
- [ ] Cognito 認証実装
- [ ] Lambda REST API (CRUD)
- [ ] DynamoDB テーブル定義
- [ ] Unit tests (pytest)

### Week 4-5: フロントエンド
- [ ] Vue 3 project セットアップ
- [ ] UI コンポーネント
- [ ] API 統合 (TanStack Query)
- [ ] Cognito ログイン画面
- [ ] Tailwind CSS スタイリング

### Week 5: 非同期処理・通知
- [ ] ECS Fargate 定義
- [ ] Python リマインダー実装
- [ ] Discord Webhook 統合
- [ ] EventBridge cron 設定
- [ ] E2E テスト (Playwright)

### Week 6: デプロイ・本番化
- [ ] GitHub Actions パイプライン
- [ ] ステージング環境テスト
- [ ] 本番デプロイ
- [ ] 監視・アラート設定
- [ ] ドキュメント完成

**合計**: 6週間 (個人ペース)

---

## 🛠️ セットアップコマンド

### 環境前提
```bash
# インストール確認
node --version  # v18+
python --version  # 3.12+
docker --version
aws --version

# AWS 認証
aws configure --profile personal
```

### プロジェクト初期化
```bash
# リポジトリ
git clone https://github.com/yours/aws-taskmanager-personal
cd aws-taskmanager-personal

# SAM (バックエンド)
sam init --runtime python3.12 --name backend
# または既存リポジトリで:
cd backend
pip install -r requirements.txt
sam build

# Vue (フロントエンド)
npm create vite@latest frontend -- --template vue-ts
cd frontend
npm install
npm run dev

# ECS (非同期)
cd ../ecs-task
docker build -t my-reminder .
```

### デプロイ
```bash
# Step 1: CloudFormation スタック作成 (全体インフラ)
aws cloudformation create-stack \
  --stack-name taskmanager-base \
  --template-body file://infrastructure/base.yaml \
  --parameters file://infrastructure/parameters-prod.json \
  --capabilities CAPABILITY_NAMED_IAM

# Step 2: SAM ビルド & デプロイ (Lambda)
cd backend
sam build
sam deploy \
  --stack-name taskmanager-api \
  --s3-bucket taskmanager-artifacts \
  --capabilities CAPABILITY_NAMED_IAM

# Step 3: フロントエンド デプロイ
cd ../frontend
npm run build
aws s3 sync dist/ s3://taskmanager-web-$(aws sts get-caller-identity --query Account --output text)/
aws cloudfront create-invalidation --distribution-id XXXXX --paths "/*"
```

**詳細は** [05-iac-strategy.md](05-iac-strategy.md) **を参照**

---

## 📊 技術スタック一覧

| レイヤー | 採用技術 |
|---------|--------|
| **フロントエンド** | Vue 3, Vite, TypeScript, Tailwind CSS |
| **API** | AWS API Gateway (REST + WebSocket) |
| **バックエンド** | AWS Lambda (Python 3.12) |
| **非同期処理** | AWS ECS Fargate (Python) |
| **データベース** | AWS DynamoDB (On-demand) |
| **キャッシング** | ElastiCache (Redis) |
| **認証** | Amazon Cognito |
| **通知** | Discord Webhook |
| **ホスティング** | CloudFront + S3 (OAC) |
| **IaC** | SAM + CloudFormation | SAM: Lambda/API Gateway, CF: 全体インフラ |
| **CI/CD** | GitHub Actions |
| **モニタリング** | CloudWatch Logs/Metrics |

---

## ❓ よくある質問

### Q1. SnapStart を使いたい（Python 非対応）
**A**: SnapStart は Java/C# のみ対応。Python は非対応ですが、以下の選択肢があります:
- Lambda を使い続ける (推奨、シンプル)
- Java 21 + SnapStart に変更 (学習コストが高い)
- ECS で Python コンテナ実行 (本設計で採用)

### Q2. なぜ Next.js ではなく Vue?
**A**: Next.js (React) はバンドルサイズが大きく、個人利用で不要なオーバーヘッド。Vue は軽量かつ十分な機能があり、最小コスト運用に適しています。

### Q3. DynamoDB は本当にコスト効率的?
**A**: はい。個人利用の低トラフィックなら On-demand で月額 <$2。万が一スケールしても自動対応。

### Q4. ElastiCache を廃止できる理由は?
**A**: WebSocket 接続管理は Lambda の環境変数や DynamoDB でも可能。Redis 月額 $15 はコストパフォーマンスが低い（個人利用）。

### Q5. ECS Fargate の代替案は?
**A**: Lambda で十分です。使わない選択肢:
```python
# Lambda で直接実行
def reminder_handler(event, context):
    # DynamoDB 検索
    # Discord 通知
    return {"statusCode": 200}
```
ECS は学習目的の導入です。

### Q6.個人利用で Cognito は必要?
**A**: 本人のみなら簡素化可能 (API Key など)。ただし習慣的対応、MFA 対応など、Cognito は学習価値が高い。

### Q7. 本番環境のみでいい理由は?
**A**: 個人利用なので:
- 開発は localhost で OK
- テスト→本番は許容リスク
- 環境複製コスト削減

---

## 🔒 セキュリティのポイント

✅ **実装した**:
- Cognito 認証 (MFA 推奨)
- JWT トークン
- TLS 1.2+ 全通信
- S3 OAC (パブリックアクセス ブロック)
- IAM 最小権限
- DynamoDB/S3 デフォルト暗号化

❌ **廃止した** (個人利用のため):
- WAF (攻撃リスク低い)
- KMS (SSE-S3 で十分)
- VPC (Lambda は VPC 不要)
- CloudTrail (ログ最小化)

---

## 📚 参考資料

### 公式ドキュメント
- [AWS Lambda with Python](https://docs.aws.amazon.com/lambda/latest/)
- [DynamoDB On-Demand](https://docs.aws.amazon.com/amazondynamodb/)
- [API Gateway WebSocket](https://docs.aws.amazon.com/apigateway/)
- [ECS Fargate](https://docs.aws.amazon.com/AmazonECS/)
- [CloudFront OAC](https://docs.aws.amazon.com/AmazonCloudFront/)

### 学習リソース
- [AWS Lambda Best Practices](https://docs.aws.amazon.com/wellarchitected/)
- [Python on AWS](https://aws.amazon.com/getting-started/hands-on/python/)
- [Discord Webhooks API](https://discord.com/developers/docs/resources/webhook)
- [Vue 3 + Vite](https://vitejs.dev/)

### コスト最適化
- [AWS Pricing Calculator](https://calculator.aws/)
- [Cost Optimization Pillar](https://docs.aws.amazon.com/wellarchitected/latest/cost-optimization-pillar/)

---

## 🤝 貢献

このドキュメントは個人プロジェクト用です。  
改善提案や質問は GitHub Discussion / Issue でお願いします。

---

## 📝 変更ログ

| 日付 | 変更内容 |
|------|---------|
| 2026-04-04 | 個人利用版設計 作成 (Vue, Python, ECS, Discord) |

---

## 🎉 いよいよ実装開始!

これらのドキュメントをベースに、楽しい個人プロジェクト開発がスタートします。

**次のステップ**:
1. リポジトリ作成 (GitHub)
2. AWS アカウント セットアップ
3. CloudFormation テンプレート作成 (Week 1)
4. バックエンド実装開始 (Week 2)

質問や相談は GitHub Issues でお気軽に! 🚀
