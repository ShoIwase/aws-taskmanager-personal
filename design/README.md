# AWS TaskManager - 設計ドキュメント

AWS ネイティブアーキテクチャで新規に構築する TaskManager アプリケーション用の設計ドキュメント群です。

## 📄 ドキュメント一覧

### 1. [00-architecture.md](00-architecture.md) - 全体アーキテクチャ設計
**内容:**
- プロジェクト概要と改善ポイント
- 全体システムアーキテクチャ図
- コンポーネント詳細説明
- セキュリティ対策
- デプロイメント戦略
- コスト見積もり (月額 ~$310)
- マイグレーション計画
- リスク & 対策

**対象読者**: PM, アーキテクト, インフラエンジニア

### 2. [01-database-design.md](01-database-design.md) - DynamoDB 詳細設計
**内容:**
- 6つのテーブル設計詳細
  - users
  - workspaces
  - tasks
  - comments
  - notifications
  - workspace-members (オプション)
- PK/SK 設計
- GSI (グローバルセカンダリインデックス) 戦略
- TTL 活用
- キャパシティ計画
- DynamoDB ベストプラクティス
- コスト削減 tips

**対象読者**: バックエンドエンジニア, データベース設計者

### 3. [02-api-specification.md](02-api-specification.md) - REST & WebSocket API 仕様
**内容:**
- 認証エンドポイント (signup, login, refresh, me)
- ワークスペース API (CRUD, invite)
- タスク API (CRUD, filtering, search)
- コメント API
- 通知 API
- WebSocket イベント定義
  - task:created, task:updated, comment:added, notification:new
- ステータスコード & エラーレスポンス

**対象読者**: バックエンドエンジニア, フロントエンドエンジニア

### 4. [03-infrastructure-design.md](03-infrastructure-design.md) - AWS インフラ設計
**内容:**
- AWS サービス構成概要
- VPC ネットワーク設計
- Cognito 認証・認可
- API Gateway (REST + WebSocket)
- Lambda 関数構成
- DynamoDB 詳細
- ElastiCache (Redis)
- S3 & CloudFront
- CloudWatch & X-Ray 監視
- CodePipeline / CodeBuild
- セキュリティ設定
- デプロイ手順
- 監視 & メンテナンス

**対象読者**: DevOps, インフラエンジニア, SRE

### 5. [04-project-initialization.md](04-project-initialization.md) - プロジェクト初期化 & 実装計画
**内容:**
- 推奨リポジトリ構成 (Monorepo)
- 初期セットアップ手順
- 実装フェーズ (Phase 0-6)
  - Phase 0: 設計 (完了)
  - Phase 1: インフラ構築 (2-3週間)
  - Phase 2: バックエンド (3-4週間)
  - Phase 3: フロントエンド (3-4週間)
  - Phase 4: テスト & QA (2週間)
  - Phase 5: Staging & 本番準備 (1-2週間)
  - Phase 6: 本番リリース (1週間)
- チーム構成 (8-10名)
- 成功指標
- リスク & 対策

**対象読者**: PM, スクラムマスター, 全チーム

---

## 🎯 クイックスタート

### 最初に読むべき順序

1. **PM向け**: [00-architecture.md](00-architecture.md) を読んで全体像把握
2. **エンジニア向け**: [04-project-initialization.md](04-project-initialization.md) でセットアップ確認
3. **バックエンド**: [01-database-design.md](01-database-design.md) → [02-api-specification.md](02-api-specification.md)
4. **フロントエンド**: [02-api-specification.md](02-api-specification.md) を確認
5. **インフラ**: [03-infrastructure-design.md](03-infrastructure-design.md) で詳細確認

---

## 📊 重要な決定事項

### アーキテクチャ

| 層 | 採用技術 | 理由 |
|---|---------|------|
| **フロントエンド** | React 19 + Vite + TypeScript | モダン、高速、開発効率 |
| **API** | AWS API Gateway + Lambda | サーバーレス、スケーラビリティ |
| **リアルタイム** | WebSocket + ElastiCache | 低遅延、スケーラビリティ |
| **データベース** | DynamoDB | 完全マネージド、スケーラビリティ |
| **認証** | Amazon Cognito | 統合認証、OAuth対応 |
| **通知** | SNS + SES | 低コスト、スケーラビリティ |
| **ホスティング** | CloudFront + S3 | エッジ配信、低コスト |
| **デプロイ** | CodePipeline + CloudFormation | 自動化、Gitライク |

### 環境戦略

- **dev**: 本番同様構成 (コスト削減のみ異なる)
- **staging**: 本番前テスト環境
- **prod**: 本番環境 (Multi-AZ, Auto Scaling)

### スケーリング戦略

| 期間 | 予想ユーザー | 推奨アクション |
|------|-----------|--------------|
| **Week 1-4** | 100 | On-demand capacity |
| **Month 1-3** | 1,000 | オンデマンドの監視 |
| **Month 3-6** | 10,000 | Auto Scaling + DAX 検討 |
| **Month 6+** | 100,000+ | グローバル展開検討 |

---

## 💰 コスト概算

### 開発環境 (月額)
- Lambda + API Gateway: ~$20
- DynamoDB: ~$10
- S3 + CloudFront: ~$3
- **小計: $33/月**

### ステージング環境 (月額)
- 本番同様構成
- **小計: $310/月**

### 本番環境 (月額, 10K MAU想定)
- **小計: $410/月** (詳細は 03-infrastructure-design.md 参照)

### コスト削減ポイント
- [ ] オンデマンド使用 (予測不可能な負荷)
- [ ] Lambda オーバープロビジョニング回避
- [ ] DynamoDB GSI 最小化
- [ ] CloudWatch ログ保持期間設定
- [ ] S3 ライフサイクルポリシー
- [ ] Reserved Capacity (本番, 長期)

---

## 🔒 セキュリティチェックリスト

- [ ] Cognito MFA 有効化
- [ ] API Gateway WAF 設定
- [ ] DynamoDB 暗号化 (KMS)
- [ ] S3 暗号化 + Block Public Access
- [ ] VPC Endpoints (PrivateLink)
- [ ] IAM: 最小権限の原則
- [ ] CloudTrail: 全 API ログ
- [ ] Secrets Manager: 認証情報管理
- [ ] TLS 1.2+: 全通信暗号化
- [ ] OWASP Top 10: 対応確認

---

## 📈 性能目標

| 指標 | 目標 | 測定方法 |
|----|----|---------|
| **API レスポンス時間** | 平均 100ms, p99 < 500ms | API Gateway + X-Ray |
| **ページロード時間** | 2秒以下 | Lighthouse |
| **WebSocket 遅延** | < 100ms | CloudWatch X-Ray |
| **可用性 (Uptime)** | 99.9% (年間 8.7h ダウン) | CloudWatch Alarms |
| **デプロイ失敗率** | < 1% | CodePipeline 履歴 |

---

## 📋 実装フェーズ別マイルストーン

```
Week 1-2:   インフラ構築 ✓
Week 3-6:   バックエンド実装 → フロントエンド並行
Week 7-8:   統合テスト & QA
Week 9:     Staging 本番化テスト
Week 10:    本番リリース 🚀
```

**合計想定期間**: 10 週間 (8-10 名チーム)

---

## 🎓 新しい技術スタックの学習

### バックエンド エンジニア向け
- [ ] AWS Lambda + TypeScript
- [ ] DynamoDB (NoSQL concepts)
- [ ] API Gateway + WebSocket
- [ ] AWS SAM / Serverless Framework

### フロントエンド エンジニア向け
- [ ] Vite (Next.js → 移行)
- [ ] Zustand (State Management)
- [ ] WebSocket 統合
- [ ] Service Workers (Offline)

### DevOps エンジニア向け
- [ ] Terraform / CloudFormation
- [ ] AWS CodePipeline
- [ ] ECS / Lambda デプロイメント
- [ ] CloudWatch & X-Ray

---

## ⚙️ 使用ツール & サービス

### AWS
- Lambda, API Gateway, DynamoDB, Cognito
- S3, CloudFront, ElastiCache
- CodePipeline, CodeBuild, CloudFormation
- CloudWatch, X-Ray, Secrets Manager

### 開発
- Node.js 20, TypeScript, React 19
- Vite, ESLint, Prettier
- Jest, Vitest, Playwright (E2E)
- Terraform, CloudFormation (IaC)

### CI/CD & 運用
- GitHub Actions
- CodePipeline / CodeBuild
- CloudFormation / Terraform
- pnpm workspace

---

## 📞 サポート & 質問

各ドキュメントは設計時点での決定を記録しています。

**実装中に疑問が生じた場合:**

1. 該当するドキュメントを確認
2. チーム内で Discussion
3. 必要に応じてドキュメントを更新 (変更ログを記録)

---

## 📝 変更ログ

| 日付 | 変更内容 | 変更者 |
|------|---------|--------|
| 2026-04-04 | 初版作成 | Design Team |

---

## 🚀 いよいよ実装開始！

これらの設計ドキュメントをベースに、エキサイティングな AWS ネイティブアプリケーション開発がスタートします。

質問や改善提案は、GitHub Discussion または Slack で共有してください！
