# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

AWS-native serverless task management app replacing a previous Next.js + Supabase stack. Personal use initially, with invite system support.

- **Frontend**: Vue 3 + Vite + TypeScript → CloudFront + S3
- **Backend**: Python 3.12 Lambda (REST + WebSocket) → API Gateway
- **Infra**: DynamoDB, Cognito, EventBridge Scheduler

Design docs (Japanese) are in `design/`.

## Commands

### Frontend (`frontend/`)

```bash
npm run dev          # Vite dev server
npm run build        # Type-check + build
npm run test:unit    # Vitest unit tests
npm run test:e2e     # Playwright E2E tests
npm run lint         # oxlint + ESLint
npm run format       # Prettier
```

### Backend (`backend/`)

```bash
pytest               # Run all tests (conftest.py sets up paths/mocks)
sam deploy           # Deploy via CloudFormation
```

### CI/CD

GitHub Actions (`.github/workflows/deploy.yml`) deploys in order: IAM → REST API role → WebSocket role → Base Infrastructure → Backend (SAM) → Frontend (S3 sync + CloudFront invalidation). Uses OIDC — no static AWS credentials.

## Architecture

### Backend (Python Lambda)

Uses **AWS Lambda Powertools** `APIGatewayRestResolver` with modular routers registered per resource (auth, workspaces, tasks, comments, categories, tags, members, notifications, settings).

**JWT/Auth**: API Gateway Cognito Authorizer validates JWT. Lambda handlers extract the user ID from `event["requestContext"]["authorizer"]["claims"]["sub"]` — never decode the JWT directly.

**Validation**: Pydantic models in each route handler. No ORM; all DB access is direct `boto3` DynamoDB calls.

**WebSocket**: A separate Lambda handles WebSocket connections; connection IDs are stored in the DynamoDB Connections table. The REST Lambda pushes changes to workspace members via the API Gateway management API.

**Reminder** (`ecs-task/reminder.py`): Despite the directory name, this now runs as a Lambda (`ReminderFunction` in `backend/sam-template.yaml`) invoked every 5 minutes by EventBridge Scheduler; it sends due-date reminders to Discord webhooks. The old ECS Fargate stack has been removed.

### Frontend (Vue 3)

State management via **Pinia** stores. Routing via **Vue Router**. API calls through a typed client layer. Composables for shared logic.

### Infrastructure (CloudFormation)

Templates in `infrastructure/` deploy: IAM roles, DynamoDB tables, Cognito user pool, S3 + CloudFront, networking. Environments (dev/staging/prod) are CloudFormation parameters.

Cost optimization: on-demand DynamoDB, WAF/X-Ray disabled for dev/staging.

### DynamoDB Key Patterns

| Table | PK | SK | Notes |
|---|---|---|---|
| users | userId | — | |
| workspaces | workspaceId | `metadata` | GSI: ownerId-createdAt |
| tasks | workspaceId | taskId | GSIs: status, dueDate, assignedTo |
| comments | taskId | commentId | |
| notifications | userId | notificationId | TTL: 30 days |
| workspace-members | workspaceId | userId | Membership relationship |
