# AWS TaskManager

Personal task management app built on AWS serverless infrastructure.

## Architecture

```
Browser
  │
  ├─ HTTPS ──► CloudFront ──► S3  (Vue 3 SPA)
  │
  ├─ REST ───► API Gateway ──► Lambda (Python)  ──► DynamoDB
  │                                              ──► Cognito
  │
  └─ WSS ────► API Gateway ──► Lambda (Python)  ──► DynamoDB (Connections)
                                                 ──► ElastiCache Redis

EventBridge Scheduler (hourly)
  └─► ECS Fargate (reminder worker) ──► DynamoDB
                                    ──► Discord Webhook
```

## Stack

| Layer | Technology |
|---|---|
| Frontend | Vue 3, TypeScript, Vite, Pinia, Vue Router |
| Backend | Python 3.12, AWS Lambda, SAM, AWS Lambda Powertools, Pydantic v2 |
| Database | DynamoDB (on-demand) |
| Auth | Amazon Cognito (JWT validated at API Gateway) |
| Realtime | API Gateway WebSocket + ElastiCache Redis |
| Hosting | S3 + CloudFront (OAC) |
| Reminders | ECS Fargate + EventBridge Scheduler |
| Notifications | In-app + Discord Webhook |
| IaC | CloudFormation + AWS SAM |
| CI/CD | GitHub Actions (OIDC — no static credentials) |

## Directory Structure

```
.
├── .github/workflows/deploy.yml   # CI/CD pipeline
├── backend/
│   ├── sam-template.yaml          # SAM template (REST + WebSocket APIs)
│   ├── src/handlers/
│   │   ├── rest_api.py            # Lambda entrypoint
│   │   ├── websocket.py           # WebSocket handler
│   │   ├── common.py              # Shared helpers
│   │   └── routes/                # One module per resource
│   │       ├── auth.py
│   │       ├── tasks.py
│   │       ├── workspaces.py
│   │       ├── members.py
│   │       ├── categories.py
│   │       ├── tags.py
│   │       ├── comments.py
│   │       ├── notifications.py
│   │       └── settings.py
│   └── tests/                     # pytest (moto for DynamoDB mocking)
├── ecs-task/
│   ├── reminder.py                # Reminder worker (runs hourly via EventBridge)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/                   # Typed API client + type definitions
│   │   ├── stores/                # Pinia stores (auth, workspace, task, notification)
│   │   ├── composables/           # useWebSocket (auto-reconnect with backoff)
│   │   ├── views/                 # Page components
│   │   └── router/                # Vue Router with auth guard
│   └── ...
└── infrastructure/
    ├── iam.yaml                   # GitHub Actions OIDC role + ECR repository
    ├── base-infrastructure.yaml   # DynamoDB, Cognito, S3, CloudFront, VPC, ElastiCache
    ├── rest-api-role.yaml         # Lambda execution role (REST)
    ├── websocket-role.yaml        # Lambda execution role (WebSocket)
    ├── sam-template.yaml          → see backend/sam-template.yaml
    └── ecs-reminder.yaml          # ECS cluster, task definition, EventBridge schedule
```

## Features

- **Tasks** — Create, update, delete with status, priority, due date, reminder
- **Subtasks** — Nested task hierarchy with progress bar
- **Assignees** — Assign workspace members to tasks
- **Categories & Tags** — Organize tasks with color-coded labels
- **Comments** — Per-task comment thread
- **Workspaces** — Multi-workspace with role-based access (owner / admin / member / viewer)
- **Realtime** — WebSocket push for task create/update/delete events
- **Reminders** — Set a `reminderAt` timestamp; ECS worker fires in-app + Discord notifications hourly
- **Discord** — Per-workspace webhook with configurable event subscriptions
- **Notifications** — In-app notification feed with read/unread state (90-day TTL)
- **Auth** — Cognito sign-up / login / forgot password (no email verification required)

## Local Development

### Backend

```bash
cd backend
pip install -r requirements-dev.txt
pytest                      # all tests (moto mocks AWS)
pytest tests/test_tasks.py  # single file
```

### Frontend

```bash
cd frontend
cp .env.example .env.local  # fill in API/WS endpoints after deploying
npm install
npm run dev                 # Vite dev server → http://localhost:5173
npm run test:unit           # Vitest unit tests
npm run type-check          # vue-tsc
npm run lint                # oxlint + ESLint
```

## First-Time Deployment

> Subsequent deploys are handled automatically by `git push` to `main`.

### 1. Bootstrap the IAM role (one-time, manual)

The GitHub Actions OIDC role must exist before CI can run. Deploy it once from your machine:

```bash
aws cloudformation deploy \
  --region ap-northeast-1 \
  --template-file infrastructure/iam.yaml \
  --stack-name TaskManager-IAM \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides EnvironmentName=prod
```

### 2. Set GitHub Secrets

| Secret | Description |
|---|---|
| `ACM_CERTIFICATE_ARN` | ACM certificate ARN (us-east-1) for the custom domain |
| `ROUTE53_HOSTED_ZONE_ID` | Route 53 hosted zone ID for DNS record creation |

### 3. Push to `main`

The pipeline deploys in this order:

```
IAM → REST API Role → WebSocket Role
  └─► Base Infrastructure (DynamoDB, Cognito, S3, CloudFront, VPC)
        └─► Backend (SAM)     ─┐
        └─► ECS Image Build    ├─► ECS Reminder Stack
        └─► Frontend (S3 sync)─┘
```

## CI/CD Pipeline

All jobs use OIDC (`aws-actions/configure-aws-credentials`) — no static AWS credentials stored in GitHub.

The frontend build injects `VITE_API_ENDPOINT` and `VITE_WS_ENDPOINT` from CloudFormation exports at build time, so `.env.local` is only needed for local development.

## DynamoDB Key Patterns

| Table | PK | SK | Notable GSIs |
|---|---|---|---|
| Users | `userId` | — | `EmailIdx` |
| Workspaces | `workspaceId` | — | — |
| WorkspaceMembers | `workspaceId` | `userId` | `UserMembershipIndex` |
| Tasks | `workspaceId` | `taskId` | `ParentIdIdx` (subtasks) |
| TaskAssignees | `taskId` | `userId` | `UserWorkspaceIdx` |
| TaskTags | `taskId` | `tagId` | — |
| Categories | `workspaceId` | `categoryId` | — |
| Tags | `workspaceId` | `tagId` | — |
| Comments | `taskId` | `commentId` | — |
| Notifications | `userId` | `notificationId` | — |
| DiscordSettings | `workspaceId` | — | — |
| Connections | `connectionId` | — | `UserIdIndex` |
