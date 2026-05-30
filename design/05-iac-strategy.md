# AWS TaskManager - IaC 戦略ガイド【個人利用版】

**選択戦略**: SAM (Serverless Application Model) + CloudFormation  
**対象環境**: 本番のみ  
**学習価値**: AWS ネイティブの標準、実務で即利用可能

---

## 📋 IaC 使い分け方針

### 採用ツール

| IaC ツール | 用途 | 拡張子 | 配置 |
|-----------|------|-------|------|
| **SAM** | サーバーレス (Lambda, API GW, DynamoDB) | `.yaml` | `backend/sam-template.yaml` |
| **CloudFormation** | インフラ全体 (S3, CloudFront, IAM) | `.yaml` | `infrastructure/base.yaml` |
| **Terraform** | - | ❌ 不要 | (使わない) |

### 理由

#### ✅ SAM を選ぶ理由
1. **Lambda 中心設計** に最適化
   - Lambda functions を簡潔に定義
   - 自動的に IAM ロール生成
   - ローカルテスト (`sam local`)

2. **API Gateway + DynamoDB** とネイティブ統合
   - Event 定義が直感的 (`Events: Api:`)
   - CORS 自動設定
   - WebSocket も対応

3. **Dockerfile 互換**
   - Lambda 実行環境をコンテナ化
   - ECS Fargate への移行が簡単

4. **CloudFormation との親和性**
   - SAM は CloudFormation に変換
   - スタック統合可能

#### ✅ CloudFormation を選ぶ理由
1. **AWS ネイティブ** の標準 IaC
   - AWS 全サービス対応
   - ドキュメント充実

2. **S3 + CloudFront (OAC)** に適切
   - SAM では UI 定義が複雑
   - CloudFormation が専門的

3. **IAM ロール・ポリシー** 一元管理
   - Cross-stack references で連携

4. **Stack Sets** でマルチリージョン対応
   - 将来の拡張に対応

#### ❌ Terraform を選ばない理由
1. **学習コスト**
   - HCL 習得が必要
   - AWS チュートリアルは CloudFormation/SAM がメイン

2. **個人利用では過度**
   - State file 管理が複雑
   - Terraform Cloud 有料プラン検討が必要

3. **AWS マイグレーション戦略に合わない**
   - AWS 内に閉じた設計なら CloudFormation が最適

4. **ECS + Fargate は SAM で十分**
   - Terraform の複雑さがメリットため込み

---

## 🏗️ 具体的なファイル構成

```
aws-taskmanager-personal/
├── backend/
│   ├── sam-template.yaml          # ← SAM: REST API, WebSocket, Lambda
│   ├── requirements.txt           # Python dependencies
│   ├── Makefile
│   └── src/
│       ├── handlers/
│       ├── services/
│       └── utils/
│
├── infrastructure/                 # ← CloudFormation: 全体インフラ
│   ├── base.yaml                  # VPC, S3, CloudFront, IAM, RDS…
│   ├── parameters-prod.json       # 本番パラメータ
│   └── outputs.yaml               # エクスポート出力
│
├── ecs-task/
│   ├── Dockerfile
│   ├── task-definition.json       # ECS タスク定義
│   └── main.py
│
└── .github/workflows/
    └── deploy.yml                 # GitHub Actions パイプライン
```

---

## 🔧 SAM テンプレート (backend/sam-template.yaml)

```yaml
AWSTemplateFormatVersion: '2010-09-09'
Transform: AWS::Serverless-2016-10-31

Description: 'TaskManager - SAM Serverless Template'

Globals:
  Function:
    Runtime: python3.12
    Timeout: 30
    MemorySize: 512
    Architectures:
      - x86_64
    Environment:
      Variables:
        DYNAMODB_ENDPOINT: !Sub 'https://dynamodb.${AWS::Region}.amazonaws.com'
        COGNITO_USER_POOL_ID: !ImportValue TaskManagerCognitoUserPoolId
        COGNITO_CLIENT_ID: !ImportValue TaskManagerCognitoClientId

Resources:
  # REST API
  TaskManagerApi:
    Type: AWS::Serverless::Api
    Properties:
      Name: TaskManager-API
      StageName: prod
      CorsPolicy:
        AllowMethods: "'GET,POST,PUT,DELETE,OPTIONS'"
        AllowHeaders: "'Authorization,Content-Type'"
        AllowOrigin: "'https://app.example.com'"
      Auth:
        DefaultAuthorizer: CognitoAuthorizer
        Authorizers:
          CognitoAuthorizer:
            UserPoolArn: !Sub 'arn:aws:cognito-idp:${AWS::Region}:${AWS::AccountId}:userpool/${CognitoUserPoolId}'

  # Lambda: REST API Handler
  RestApiFunction:
    Type: AWS::Serverless::Function
    Properties:
      FunctionName: TaskManager-REST-API
      CodeUri: src/handlers/
      Handler: rest_api.handler
      Policies:
        - DynamoDBCrudPolicy:
            TableName: !ImportValue TasksTableName
        - CloudWatchLogsFullAccess
      Events:
        GetWorkspaces:
          Type: Api
          Properties:
            RestApiId: !Ref TaskManagerApi
            Path: /workspaces
            Method: GET
        CreateTask:
          Type: Api
          Properties:
            RestApiId: !Ref TaskManagerApi
            Path: /workspaces/{wsId}/tasks
            Method: POST
        UpdateTask:
          Type: Api
          Properties:
            RestApiId: !Ref TaskManagerApi
            Path: /workspaces/{wsId}/tasks/{taskId}
            Method: PUT

  # Lambda: WebSocket Handler
  WebSocketFunction:
    Type: AWS::Serverless::Function
    Properties:
      FunctionName: TaskManager-WebSocket
      CodeUri: src/handlers/
      Handler: websocket.handler
      Policies:
        - DynamoDBCrudPolicy:
            TableName: !ImportValue ConnectionsTableName
        - CloudWatchLogsFullAccess
      Events:
        Connect:
          Type: Api
          Properties:
            RestApiId: !Ref TaskManagerWebSocketApi
            Path: $connect
            Method: POST
        Disconnect:
          Type: Api
          Properties:
            RestApiId: !Ref TaskManagerWebSocketApi
            Path: $disconnect
            Method: POST
        Message:
          Type: Api
          Properties:
            RestApiId: !Ref TaskManagerWebSocketApi
            Path: $default
            Method: POST

  # WebSocket API
  TaskManagerWebSocketApi:
    Type: AWS::Serverless::Api
    Properties:
      Name: TaskManager-WebSocket
      StageName: prod
      ProtocolType: WEBSOCKET
      RouteSelectionExpression: $request.body.action

  # DynamoDB Tables (imported from base.yaml)
  # - Tasks Table
  # - Users Table
  # - Workspaces Table
  # - etc.

Outputs:
  RestApiEndpoint:
    Description: REST API Gateway endpoint
    Value: !Sub 'https://${TaskManagerApi}.execute-api.${AWS::Region}.amazonaws.com/prod'
    Export:
      Name: TaskManagerRestApiEndpoint

  WebSocketEndpoint:
    Description: WebSocket API Gateway endpoint
    Value: !Sub 'wss://${TaskManagerWebSocketApi}.execute-api.${AWS::Region}.amazonaws.com/prod'
    Export:
      Name: TaskManagerWebSocketEndpoint

  RestApiFunctionArn:
    Description: REST API Lambda ARN
    Value: !GetAtt RestApiFunction.Arn
    Export:
      Name: TaskManagerRestApiFunctionArn
```

---

## 🎯 CloudFormation テンプレート (infrastructure/base.yaml)

```yaml
AWSTemplateFormatVersion: '2010-09-09'

Description: 'TaskManager - Base Infrastructure (CloudFormation)'

Parameters:
  EnvironmentName:
    Type: String
    Default: prod
    Description: Environment name
  
  DomainName:
    Type: String
    Default: app.example.com
    Description: CloudFront domain

Resources:
  # === S3 Bucket (Frontend) ===
  WebsiteBucket:
    Type: AWS::S3::Bucket
    Properties:
      BucketName: !Sub 'taskmanager-web-${AWS::AccountId}'
      BucketEncryption:
        ServerSideEncryptionConfiguration:
          - ServerSideEncryptionByDefault:
              SSEAlgorithm: AES256
      PublicAccessBlockConfiguration:
        BlockPublicAcls: true
        BlockPublicPolicy: true
        IgnorePublicAcls: true
        RestrictPublicBuckets: true
      VersioningConfiguration:
        Status: Enabled

  # === CloudFront OAC (Origin Access Control) ===
  CloudFrontOAC:
    Type: AWS::CloudFront::OriginAccessControl
    Properties:
      OriginAccessControlConfig:
        Name: !Sub 'OAC-${AWS::StackName}'
        OriginAccessControlType: s3
        SigningBehavior: always
        SigningProtocol: sigv4

  # === S3 Bucket Policy (OAC アクセス) ===
  BucketPolicy:
    Type: AWS::S3::BucketPolicy
    Properties:
      Bucket: !Ref WebsiteBucket
      PolicyText:
        Version: '2012-10-17'
        Statement:
          - Effect: Allow
            Principal:
              Service: cloudfront.amazonaws.com
            Action: 's3:GetObject'
            Resource: !Sub '${WebsiteBucket.Arn}/*'
            Condition:
              StringEquals:
                AWS:SourceArn: !Sub 'arn:aws:cloudfront::${AWS::AccountId}:distribution/${CloudFrontDistribution}'

  # === CloudFront Distribution ===
  CloudFrontDistribution:
    Type: AWS::CloudFront::Distribution
    Properties:
      DistributionConfig:
        Enabled: true
        DefaultRootObject: index.html
        Origins:
          - Id: S3Origin
            DomainName: !GetAtt WebsiteBucket.RegionalDomainName
            S3OriginConfig:
              # 注: OAI ではなく OAC を使う場合は下記
            OriginAccessControlId: !GetAtt CloudFrontOAC.Id
        DefaultCacheBehavior:
          AllowedMethods:
            - GET
            - HEAD
          CachePolicyId: 658327ea-f89d-4fab-a63d-7e88639e58f6  # Managed-CachingOptimized
          Compress: true
          TargetOriginId: S3Origin
          ViewerProtocolPolicy: redirect-to-https
        CacheBehaviors:
          - PathPattern: '/index.html'
            CachePolicyId: 4135ea3d-c35d-46eb-81d7-reHIPE0be1c7  # Managed-CachingDisabled
            TargetOriginId: S3Origin
            ViewerProtocolPolicy: https-only
        ViewerProtocolPolicy: redirect-to-https
        HttpVersion: http2and3

  # === DynamoDB Tables ===
  UsersTable:
    Type: AWS::DynamoDB::Table
    Properties:
      TableName: !Sub 'TaskManager-Users-${EnvironmentName}'
      BillingMode: PAY_PER_REQUEST
      AttributeDefinitions:
        - AttributeName: userId
          AttributeType: S
        - AttributeName: email
          AttributeType: S
      KeySchema:
        - AttributeName: userId
          KeyType: HASH
      GlobalSecondaryIndexes:
        - IndexName: EmailIdx
          KeySchema:
            - AttributeName: email
              KeyType: HASH
          Projection:
            ProjectionType: ALL
      StreamSpecification:
        StreamViewType: NEW_AND_OLD_IMAGES
      PointInTimeRecoverySpecification:
        PointInTimeRecoveryEnabled: true

  TasksTable:
    Type: AWS::DynamoDB::Table
    Properties:
      TableName: !Sub 'TaskManager-Tasks-${EnvironmentName}'
      BillingMode: PAY_PER_REQUEST
      AttributeDefinitions:
        - AttributeName: workspaceId
          AttributeType: S
        - AttributeName: taskId
          AttributeType: S
        - AttributeName: status
          AttributeType: S
        - AttributeName: dueDate
          AttributeType: N
      KeySchema:
        - AttributeName: workspaceId
          KeyType: HASH
        - AttributeName: taskId
          KeyType: RANGE
      GlobalSecondaryIndexes:
        - IndexName: StatusIdx
          KeySchema:
            - AttributeName: workspaceId
              KeyType: HASH
            - AttributeName: status
              KeyType: RANGE
          Projection:
            ProjectionType: ALL
        - IndexName: DueDateIdx
          KeySchema:
            - AttributeName: workspaceId
              KeyType: HASH
            - AttributeName: dueDate
              KeyType: RANGE
          Projection:
            ProjectionType: ALL
      StreamSpecification:
        StreamViewType: NEW_AND_OLD_IMAGES
      PointInTimeRecoverySpecification:
        PointInTimeRecoveryEnabled: true
      TimeToLiveSpecification:
        AttributeName: expiresAt
        Enabled: true

  # === Cognito User Pool ===
  CognitoUserPool:
    Type: AWS::Cognito::UserPool
    Properties:
      UserPoolName: !Sub 'TaskManager-${EnvironmentName}'
      Policies:
        PasswordPolicy:
          MinimumLength: 12
          RequireUppercase: true
          RequireLowercase: true
          RequireNumbers: true
          RequireSymbols: true
      Schema:
        - Name: email
          AttributeDataType: String
          Mutable: true
          Required: true
        - Name: name
          AttributeDataType: String
          Mutable: true

  CognitoUserPoolClient:
    Type: AWS::Cognito::UserPoolClient
    Properties:
      UserPoolId: !Ref CognitoUserPool
      ClientName: TaskManager-Client
      GenerateSecret: false
      ExplicitAuthFlows:
        - ALLOW_USER_PASSWORD_AUTH
        - ALLOW_REFRESH_TOKEN_AUTH
      AllowedOAuthFlows:
        - code
      AllowedOAuthScopes:
        - email
        - openid
        - profile
      AllowedOAuthFlowsUserPoolClient: true

  # === IAM Role for Lambda ===
  LambdaExecutionRole:
    Type: AWS::IAM::Role
    Properties:
      AssumeRolePolicyDocument:
        Version: '2012-10-17'
        Statement:
          - Effect: Allow
            Principal:
              Service: lambda.amazonaws.com
            Action: 'sts:AssumeRole'
      ManagedPolicyArns:
        - arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
      Policies:
        - PolicyName: DynamoDBAccess
          PolicyDocument:
            Version: '2012-10-17'
            Statement:
              - Effect: Allow
                Action:
                  - 'dynamodb:GetItem'
                  - 'dynamodb:PutItem'
                  - 'dynamodb:UpdateItem'
                  - 'dynamodb:Query'
                Resource: !Sub 'arn:aws:dynamodb:${AWS::Region}:${AWS::AccountId}:table/TaskManager-*'

  # === IAM Role for ECS Task ===
  ECSTaskExecutionRole:
    Type: AWS::IAM::Role
    Properties:
      AssumeRolePolicyDocument:
        Version: '2012-10-17'
        Statement:
          - Effect: Allow
            Principal:
              Service: ecs-tasks.amazonaws.com
            Action: 'sts:AssumeRole'
      ManagedPolicyArns:
        - arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy
      Policies:
        - PolicyName: DynamoDBAccess
          PolicyDocument:
            Version: '2012-10-17'
            Statement:
              - Effect: Allow
                Action:
                  - 'dynamodb:Query'
                  - 'dynamodb:Scan'
                Resource: !Sub 'arn:aws:dynamodb:${AWS::Region}:${AWS::AccountId}:table/TaskManager-Tasks-*'

Outputs:
  WebsiteBucket:
    Description: S3 bucket for website
    Value: !Ref WebsiteBucket
    Export:
      Name: !Sub '${AWS::StackName}-WebsiteBucket'

  CloudFrontDomainName:
    Description: CloudFront domain
    Value: !GetAtt CloudFrontDistribution.DomainName
    Export:
      Name: !Sub '${AWS::StackName}-CloudFrontDomainName'

  CognitoUserPoolId:
    Description: Cognito User Pool ID
    Value: !Ref CognitoUserPool
    Export:
      Name: TaskManagerCognitoUserPoolId

  TasksTableName:
    Description: DynamoDB Tasks table
    Value: !Ref TasksTable
    Export:
      Name: TasksTableName

  LambdaExecutionRoleArn:
    Description: Lambda Execution Role ARN
    Value: !GetAtt LambdaExecutionRole.Arn
    Export:
      Name: TaskManagerLambdaExecutionRoleArn
```

---

## 🚀 デプロイフロー

### Step 1: CloudFormation スタック作成 (インフラ全体)

```bash
# CloudFormation スタック作成
aws cloudformation create-stack \
  --stack-name taskmanager-base \
  --template-body file://infrastructure/base.yaml \
  --parameters file://infrastructure/parameters-prod.json \
  --capabilities CAPABILITY_NAMED_IAM \
  --region ap-northeast-1

# スタック作成待機
aws cloudformation wait stack-create-complete \
  --stack-name taskmanager-base \
  --region ap-northeast-1

# 出力確認 (Exports)
aws cloudformation list-exports \
  --region ap-northeast-1 | grep TaskManager
```

### Step 2: SAM ビルド & デプロイ (Lambda)

```bash
cd backend

# SAM ビルド
sam build

# SAM デプロイ (ガイド付き)
sam deploy --guided
# 以下を入力:
# - Stack Name: taskmanager-api
# - Region: ap-northeast-1
# - Capabilities: CAPABILITY_NAMED_IAM
# - S3 Bucket: (新規作成)
# - Parameters: (CloudFormation outputs から参照)

# または直接デプロイ
sam deploy \
  --stack-name taskmanager-api \
  --region ap-northeast-1 \
  --s3-bucket taskmanager-artifacts \
  --capabilities CAPABILITY_NAMED_IAM \
  --no-confirm-changeset
```

### Step 3: フロントエンド デプロイ

```bash
cd frontend
npm run build

# S3 同期
aws s3 sync dist/ \
  s3://taskmanager-web-$(aws sts get-caller-identity --query Account --output text)/ \
  --delete

# CloudFront キャッシュ無効化
aws cloudfront create-invalidation \
  --distribution-id $(aws cloudformation describe-stacks \
    --stack-name taskmanager-base \
    --query 'Stacks[0].Outputs[?OutputKey==`CloudFrontDistributionId`].OutputValue' \
    --output text) \
  --paths "/*"
```

---

## 📝 GitHub Actions パイプライン (.github/workflows/deploy.yml)

```yaml
name: Deploy TaskManager

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v3

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v2
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: ap-northeast-1

      # == CloudFormation ==
      - name: Deploy CloudFormation Stack
        run: |
          aws cloudformation deploy \
            --template-file infrastructure/base.yaml \
            --stack-name taskmanager-base \
            --parameter-overrides EnvironmentName=prod \
            --capabilities CAPABILITY_NAMED_IAM \
            --no-fail-on-empty-changeset

      # == SAM / Lambda ==
      - name: Build and Deploy SAM
        run: |
          pip install aws-sam-cli
          cd backend
          sam build
          sam deploy \
            --stack-name taskmanager-api \
            --s3-bucket taskmanager-artifacts \
            --no-confirm-changeset \
            --capabilities CAPABILITY_NAMED_IAM

      # == Frontend ==
      - name: Build and Deploy Frontend
        run: |
          cd frontend
          npm install
          npm run build
          aws s3 sync dist/ s3://taskmanager-web-${{ secrets.AWS_ACCOUNT_ID }}/ --delete

      - name: Invalidate CloudFront Cache
        run: |
          DISTRO_ID=$(aws cloudformation describe-stacks \
            --stack-name taskmanager-base \
            --query 'Stacks[0].Outputs[?OutputKey==`CloudFrontDistributionId`].OutputValue' \
            --output text)
          aws cloudfront create-invalidation \
            --distribution-id $DISTRO_ID \
            --paths "/*"
```

---

## 🔗 スタック間連携

両テンプレートは `Exports` で連携:

```yaml
# base.yaml (CloudFormation)
Outputs:
  CognitoUserPoolId:
    Export:
      Name: TaskManagerCognitoUserPoolId
  TasksTableName:
    Export:
      Name: TasksTableName

# sam-template.yaml (SAM)
Environment:
  Variables:
    COGNITO_USER_POOL_ID: !ImportValue TaskManagerCognitoUserPoolId
    TASKS_TABLE: !ImportValue TasksTableName
```

---

## ✅ 利点

1. **シンプルさ**: SAM は Lambda 定義が簡潔
2. **統一性**: CloudFormation で全体管理
3. **テスト容易**: `sam local` でローカル実行
4. **AWS 標準**: 将来、AWS 資格試験対応
5. **学習価値**: IaC ベストプラクティス習得

---

## ❌ 注意点

1. **SAM は CloudFormation に変換** される
   - デバッグ時は generated CloudFormation 確認
   - 出力ファイルが複雑になる場合あり

2. **スタック依存関係**
   - base.yaml を先にデプロイ必須
   - Exports が存在しないとエラー

3. **削除時の順序**
   - sam delete → cloudformation delete スタック逆順

4. **状態管理**
   - CloudFormation は AWS 内で状態管理
   - Terraform より簡単だが、エクスポート関連のトラブル注意

---

## まとめ

**SAM + CloudFormation** は個人利用版に**最適**:

- ✅ Lambda 重視 → SAM でシンプル
- ✅ 全体インフラ → CloudFormation で統一
- ✅ 学習価値 → AWS 標準、スキル転換性高い
- ✅ 最小コスト → Terraform Cloud 等のコスト不要
- ✅ 小規模チーム → 複雑な状態管理不要

時間があれば、将来的に Terraform に移行することも容易です!
