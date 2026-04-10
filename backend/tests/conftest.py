"""
Shared pytest fixtures for all backend tests.

All AWS calls are intercepted by moto — no real AWS credentials needed.
"""
import json
import os
import time
import uuid

import boto3
import pytest
from moto import mock_aws

# ── Env vars must be set before any handler import ────────────────────────────
os.environ.update({
    'AWS_DEFAULT_REGION':             'us-east-1',
    'AWS_ACCESS_KEY_ID':              'testing',
    'AWS_SECRET_ACCESS_KEY':          'testing',
    'AWS_SECURITY_TOKEN':             'testing',
    'AWS_SESSION_TOKEN':              'testing',
    'USERS_TABLE':                    'TaskManager-Users-test',
    'TASKS_TABLE':                    'TaskManager-Tasks-test',
    'WORKSPACES_TABLE':               'TaskManager-Workspaces-test',
    'CONNECTIONS_TABLE':              'TaskManager-Connections-test',
    'WORKSPACE_MEMBERS_TABLE':        'TaskManager-WorkspaceMembers-test',
    'CATEGORIES_TABLE':               'TaskManager-Categories-test',
    'TAGS_TABLE':                     'TaskManager-Tags-test',
    'TASK_ASSIGNEES_TABLE':           'TaskManager-TaskAssignees-test',
    'TASK_TAGS_TABLE':                'TaskManager-TaskTags-test',
    'COMMENTS_TABLE':                 'TaskManager-Comments-test',
    'NOTIFICATIONS_TABLE':            'TaskManager-Notifications-test',
    'DISCORD_SETTINGS_TABLE':         'TaskManager-DiscordSettings-test',
    'COGNITO_USER_POOL_ID':           'us-east-1_testpool',
    'COGNITO_CLIENT_ID':              'testclient',
    'WEBSOCKET_API_ID':               '',          # blank → broadcast は no-op
    'POWERTOOLS_SERVICE_NAME':        'taskmanager-test',
    'POWERTOOLS_METRICS_NAMESPACE':   'TaskManager',
    'POWERTOOLS_TRACE_DISABLED':      'true',
    'POWERTOOLS_LOGGER_LOG_EVENT':    'false',
})


# ─────────────────────────────────────────────────────────────────────────────
# Table schema definitions
# ─────────────────────────────────────────────────────────────────────────────
TABLE_SCHEMAS = [
    dict(
        TableName='TaskManager-Users-test',
        KeySchema=[{'AttributeName': 'userId', 'KeyType': 'HASH'}],
        AttributeDefinitions=[
            {'AttributeName': 'userId', 'AttributeType': 'S'},
            {'AttributeName': 'email',  'AttributeType': 'S'},
        ],
        GlobalSecondaryIndexes=[{
            'IndexName': 'EmailIdx',
            'KeySchema': [{'AttributeName': 'email', 'KeyType': 'HASH'}],
            'Projection': {'ProjectionType': 'ALL'},
        }],
        BillingMode='PAY_PER_REQUEST',
    ),
    dict(
        TableName='TaskManager-Workspaces-test',
        KeySchema=[{'AttributeName': 'workspaceId', 'KeyType': 'HASH'}],
        AttributeDefinitions=[{'AttributeName': 'workspaceId', 'AttributeType': 'S'}],
        BillingMode='PAY_PER_REQUEST',
    ),
    dict(
        TableName='TaskManager-WorkspaceMembers-test',
        KeySchema=[
            {'AttributeName': 'workspaceId', 'KeyType': 'HASH'},
            {'AttributeName': 'userId',       'KeyType': 'RANGE'},
        ],
        AttributeDefinitions=[
            {'AttributeName': 'workspaceId', 'AttributeType': 'S'},
            {'AttributeName': 'userId',       'AttributeType': 'S'},
        ],
        GlobalSecondaryIndexes=[{
            'IndexName': 'UserMembershipIndex',
            'KeySchema': [
                {'AttributeName': 'userId',       'KeyType': 'HASH'},
                {'AttributeName': 'workspaceId',  'KeyType': 'RANGE'},
            ],
            'Projection': {'ProjectionType': 'ALL'},
        }],
        BillingMode='PAY_PER_REQUEST',
    ),
    dict(
        TableName='TaskManager-Tasks-test',
        KeySchema=[
            {'AttributeName': 'workspaceId', 'KeyType': 'HASH'},
            {'AttributeName': 'taskId',       'KeyType': 'RANGE'},
        ],
        AttributeDefinitions=[
            {'AttributeName': 'workspaceId', 'AttributeType': 'S'},
            {'AttributeName': 'taskId',       'AttributeType': 'S'},
            {'AttributeName': 'parentId',     'AttributeType': 'S'},
        ],
        GlobalSecondaryIndexes=[{
            'IndexName': 'ParentIdIdx',
            'KeySchema': [
                {'AttributeName': 'parentId', 'KeyType': 'HASH'},
                {'AttributeName': 'taskId',   'KeyType': 'RANGE'},
            ],
            'Projection': {'ProjectionType': 'ALL'},
        }],
        BillingMode='PAY_PER_REQUEST',
    ),
    dict(
        TableName='TaskManager-Categories-test',
        KeySchema=[
            {'AttributeName': 'workspaceId', 'KeyType': 'HASH'},
            {'AttributeName': 'categoryId',  'KeyType': 'RANGE'},
        ],
        AttributeDefinitions=[
            {'AttributeName': 'workspaceId', 'AttributeType': 'S'},
            {'AttributeName': 'categoryId',  'AttributeType': 'S'},
        ],
        BillingMode='PAY_PER_REQUEST',
    ),
    dict(
        TableName='TaskManager-Tags-test',
        KeySchema=[
            {'AttributeName': 'workspaceId', 'KeyType': 'HASH'},
            {'AttributeName': 'tagId',        'KeyType': 'RANGE'},
        ],
        AttributeDefinitions=[
            {'AttributeName': 'workspaceId', 'AttributeType': 'S'},
            {'AttributeName': 'tagId',        'AttributeType': 'S'},
        ],
        BillingMode='PAY_PER_REQUEST',
    ),
    dict(
        TableName='TaskManager-TaskAssignees-test',
        KeySchema=[
            {'AttributeName': 'taskId', 'KeyType': 'HASH'},
            {'AttributeName': 'userId', 'KeyType': 'RANGE'},
        ],
        AttributeDefinitions=[
            {'AttributeName': 'taskId',       'AttributeType': 'S'},
            {'AttributeName': 'userId',       'AttributeType': 'S'},
            {'AttributeName': 'workspaceId',  'AttributeType': 'S'},
        ],
        GlobalSecondaryIndexes=[{
            'IndexName': 'UserWorkspaceIdx',
            'KeySchema': [
                {'AttributeName': 'userId',      'KeyType': 'HASH'},
                {'AttributeName': 'workspaceId', 'KeyType': 'RANGE'},
            ],
            'Projection': {'ProjectionType': 'ALL'},
        }],
        BillingMode='PAY_PER_REQUEST',
    ),
    dict(
        TableName='TaskManager-TaskTags-test',
        KeySchema=[
            {'AttributeName': 'taskId', 'KeyType': 'HASH'},
            {'AttributeName': 'tagId',  'KeyType': 'RANGE'},
        ],
        AttributeDefinitions=[
            {'AttributeName': 'taskId', 'AttributeType': 'S'},
            {'AttributeName': 'tagId',  'AttributeType': 'S'},
        ],
        BillingMode='PAY_PER_REQUEST',
    ),
    dict(
        TableName='TaskManager-Comments-test',
        KeySchema=[
            {'AttributeName': 'taskId',    'KeyType': 'HASH'},
            {'AttributeName': 'commentId', 'KeyType': 'RANGE'},
        ],
        AttributeDefinitions=[
            {'AttributeName': 'taskId',    'AttributeType': 'S'},
            {'AttributeName': 'commentId', 'AttributeType': 'S'},
        ],
        BillingMode='PAY_PER_REQUEST',
    ),
    dict(
        TableName='TaskManager-Notifications-test',
        KeySchema=[
            {'AttributeName': 'userId',         'KeyType': 'HASH'},
            {'AttributeName': 'notificationId', 'KeyType': 'RANGE'},
        ],
        AttributeDefinitions=[
            {'AttributeName': 'userId',         'AttributeType': 'S'},
            {'AttributeName': 'notificationId', 'AttributeType': 'S'},
        ],
        BillingMode='PAY_PER_REQUEST',
    ),
    dict(
        TableName='TaskManager-DiscordSettings-test',
        KeySchema=[{'AttributeName': 'workspaceId', 'KeyType': 'HASH'}],
        AttributeDefinitions=[{'AttributeName': 'workspaceId', 'AttributeType': 'S'}],
        BillingMode='PAY_PER_REQUEST',
    ),
    dict(
        TableName='TaskManager-Connections-test',
        KeySchema=[{'AttributeName': 'connectionId', 'KeyType': 'HASH'}],
        AttributeDefinitions=[
            {'AttributeName': 'connectionId', 'AttributeType': 'S'},
            {'AttributeName': 'userId',        'AttributeType': 'S'},
        ],
        GlobalSecondaryIndexes=[{
            'IndexName': 'UserIdIndex',
            'KeySchema': [{'AttributeName': 'userId', 'KeyType': 'HASH'}],
            'Projection': {'ProjectionType': 'ALL'},
        }],
        BillingMode='PAY_PER_REQUEST',
    ),
]


# ─────────────────────────────────────────────────────────────────────────────
# Main fixture: starts moto, creates all tables, yields a helper object
# ─────────────────────────────────────────────────────────────────────────────
class DDBHelper:
    """Convenience wrapper for seeding test data."""

    def __init__(self, resource):
        self.r = resource

    def tbl(self, name: str):
        return self.r.Table(name)

    # ── Seed helpers ──────────────────────────────────────────────────────────

    def seed_user(self, user_id: str, email: str = '', display_name: str = 'Test User') -> dict:
        item = {
            'userId':      user_id,
            'email':       email or f'{user_id}@example.com',
            'displayName': display_name,
            'avatarUrl':   '',
            'timezone':    'Asia/Tokyo',
            'createdAt':   int(time.time()),
            'updatedAt':   int(time.time()),
        }
        self.tbl('TaskManager-Users-test').put_item(Item=item)
        return item

    def seed_workspace(self, ws_id: str, owner_id: str, name: str = 'Test WS') -> dict:
        now = int(time.time())
        item = {
            'workspaceId': ws_id,
            'name':        name,
            'description': '',
            'createdBy':   owner_id,
            'createdAt':   now,
            'updatedAt':   now,
        }
        self.tbl('TaskManager-Workspaces-test').put_item(Item=item)
        self.seed_member(ws_id, owner_id, 'owner')
        return item

    def seed_member(self, ws_id: str, user_id: str, role: str = 'member') -> dict:
        item = {
            'workspaceId': ws_id,
            'userId':      user_id,
            'role':        role,
            'joinedAt':    int(time.time()),
        }
        self.tbl('TaskManager-WorkspaceMembers-test').put_item(Item=item)
        return item

    def seed_task(self, ws_id: str, task_id: str, creator_id: str, **kwargs) -> dict:
        now = int(time.time())
        item = {
            'workspaceId': ws_id,
            'taskId':      task_id,
            'createdBy':   creator_id,
            'title':       kwargs.get('title', 'Test Task'),
            'description': kwargs.get('description', ''),
            'status':      kwargs.get('status', 'todo'),
            'priority':    kwargs.get('priority', 'medium'),
            'sortOrder':   now,
            'createdAt':   now,
            'updatedAt':   now,
            **{k: v for k, v in kwargs.items()
               if k not in ('title', 'description', 'status', 'priority')},
        }
        self.tbl('TaskManager-Tasks-test').put_item(Item=item)
        return item

    def seed_category(self, ws_id: str, cat_id: str, name: str = 'Cat', color: str = '#6366f1') -> dict:
        item = {
            'workspaceId': ws_id,
            'categoryId':  cat_id,
            'name':        name,
            'color':       color,
            'createdBy':   'system',
            'createdAt':   int(time.time()),
        }
        self.tbl('TaskManager-Categories-test').put_item(Item=item)
        return item

    def seed_tag(self, ws_id: str, tag_id: str, name: str = 'Tag', color: str = '#64748b') -> dict:
        item = {
            'workspaceId': ws_id,
            'tagId':       tag_id,
            'name':        name,
            'color':       color,
            'createdBy':   'system',
            'createdAt':   int(time.time()),
        }
        self.tbl('TaskManager-Tags-test').put_item(Item=item)
        return item

    def seed_notification(self, user_id: str, notif_id: str, is_read: bool = False) -> dict:
        item = {
            'userId':         user_id,
            'notificationId': notif_id,
            'type':           'test',
            'title':          'Test notification',
            'body':           'body text',
            'metadata':       {},
            'isRead':         is_read,
            'createdAt':      int(time.time()),
        }
        self.tbl('TaskManager-Notifications-test').put_item(Item=item)
        return item


@pytest.fixture()
def aws_env():
    """Start moto, create all DynamoDB tables, yield a DDBHelper."""
    with mock_aws():
        ddb = boto3.resource('dynamodb', region_name='us-east-1')
        for schema in TABLE_SCHEMAS:
            ddb.create_table(**schema)
        yield DDBHelper(ddb)


# ─────────────────────────────────────────────────────────────────────────────
# API event builder
# ─────────────────────────────────────────────────────────────────────────────
def make_event(
    method: str,
    path: str,
    path_params: dict | None = None,
    body: dict | None = None,
    qs: dict | None = None,
    user_id: str = 'user-owner',
) -> dict:
    """Build a minimal API Gateway REST event for aws-lambda-powertools resolver."""
    return {
        'httpMethod':            method,
        'path':                  path,
        'pathParameters':        path_params or {},
        'queryStringParameters': qs,
        'multiValueQueryStringParameters': None,
        'headers':               {'Authorization': 'Bearer faketoken', 'Content-Type': 'application/json'},
        'multiValueHeaders':     {},
        'body':                  json.dumps(body) if body is not None else None,
        'isBase64Encoded':       False,
        'requestContext': {
            'resourcePath': path,
            'httpMethod':   method,
            'authorizer': {
                'claims': {'sub': user_id},
            },
        },
        'resource': path,
        'stageVariables': None,
    }
