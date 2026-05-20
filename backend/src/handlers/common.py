"""Shared utilities for all route handlers."""
import json
import os
import time
import uuid
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key, Attr
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.event_handler.api_gateway import Response
from aws_lambda_powertools.event_handler import content_types

logger = Logger()
tracer = Tracer()

# ── AWS clients (module-level for Lambda warm-start reuse) ───────────────────
dynamodb = boto3.resource('dynamodb')
cognito  = boto3.client('cognito-idp')

# ── Environment ───────────────────────────────────────────────────────────────
USERS_TABLE              = os.environ['USERS_TABLE']
TASKS_TABLE              = os.environ['TASKS_TABLE']
WORKSPACES_TABLE         = os.environ['WORKSPACES_TABLE']
CONNECTIONS_TABLE        = os.environ['CONNECTIONS_TABLE']
WORKSPACE_MEMBERS_TABLE  = os.environ['WORKSPACE_MEMBERS_TABLE']
CATEGORIES_TABLE         = os.environ['CATEGORIES_TABLE']
TAGS_TABLE               = os.environ['TAGS_TABLE']
TASK_ASSIGNEES_TABLE     = os.environ['TASK_ASSIGNEES_TABLE']
TASK_TAGS_TABLE          = os.environ['TASK_TAGS_TABLE']
COMMENTS_TABLE           = os.environ['COMMENTS_TABLE']
NOTIFICATIONS_TABLE      = os.environ['NOTIFICATIONS_TABLE']
DISCORD_SETTINGS_TABLE   = os.environ['DISCORD_SETTINGS_TABLE']
COGNITO_USER_POOL_ID     = os.environ['COGNITO_USER_POOL_ID']
COGNITO_CLIENT_ID        = os.environ['COGNITO_CLIENT_ID']
WEBSOCKET_API_ID         = os.environ.get('WEBSOCKET_API_ID', '')
AWS_REGION               = os.environ.get('AWS_DEFAULT_REGION', 'ap-northeast-1')

# ── Table shortcuts ───────────────────────────────────────────────────────────
def tbl(name: str):
    return dynamodb.Table(name)

# ── JSON / response helpers ───────────────────────────────────────────────────
def _decimal(obj):
    if isinstance(obj, Decimal):
        return int(obj) if obj % 1 == 0 else float(obj)
    raise TypeError

def _json(obj: object) -> str:
    return json.dumps(obj, default=_decimal)

_SECURE_HEADERS = {
    'X-Content-Type-Options': 'nosniff',
    'Cache-Control': 'no-store',
    'X-Frame-Options': 'DENY',
    'Strict-Transport-Security': 'max-age=31536000; includeSubDomains',
}

def ok(body: object, status: int = 200) -> Response:
    return Response(
        status_code=status,
        content_type=content_types.APPLICATION_JSON,
        body=_json(body),
        headers=_SECURE_HEADERS,
    )

def err(message: str, status: int = 400) -> Response:
    return Response(
        status_code=status,
        content_type=content_types.APPLICATION_JSON,
        body=_json({'error': message}),
        headers=_SECURE_HEADERS,
    )

def validation_err(exc) -> Response:
    """Return a generic 400 without exposing internal Pydantic field paths."""
    # Log full details server-side; return only a summary to the client.
    logger.debug('Validation error', extra={'detail': str(exc)})
    return err('入力値が無効です。必須項目を確認してください。')

# ── Auth helpers ──────────────────────────────────────────────────────────────
def get_user_id(router) -> str:
    """
    Extract sub from the Cognito Authorizer claims injected by API Gateway.
    The JWT was already verified by API Gateway before Lambda was invoked.
    """
    claims = (
        router.current_event.request_context.authorizer.get('claims', {})
        if router.current_event.request_context.authorizer else {}
    )
    uid = claims.get('sub')
    if not uid:
        raise PermissionError('Unauthorized')
    return uid

# ── Membership helpers ────────────────────────────────────────────────────────
ROLE_ORDER = {'owner': 4, 'admin': 3, 'member': 2, 'viewer': 1}

def get_membership(ws_id: str, user_id: str) -> dict | None:
    """Return workspace_members item or None if not a member."""
    resp = tbl(WORKSPACE_MEMBERS_TABLE).get_item(
        Key={'workspaceId': ws_id, 'userId': user_id}
    )
    return resp.get('Item')

def require_membership(ws_id: str, user_id: str, min_role: str = 'viewer') -> dict:
    """Return membership item; raise ValueError if not a member or insufficient role."""
    item = get_membership(ws_id, user_id)
    if not item:
        raise ValueError('Workspace not found or access denied')
    if ROLE_ORDER.get(item.get('role', ''), 0) < ROLE_ORDER.get(min_role, 0):
        raise PermissionError(f'Requires role: {min_role}')
    return item

# ── Notification helpers ──────────────────────────────────────────────────────
def _send_discord(webhook_url: str, notif_type: str, title: str, body: str) -> str | None:
    """Send a Discord notification. Returns None on success, error string on failure."""
    import urllib.request, urllib.error
    COLOR_MAP = {
        'task_assigned':       0x6366f1,
        'task_reminder':       0x3b82f6,
        'task_due_soon':       0xf59e0b,
        'task_overdue':        0xef4444,
        'comment_added':       0x10b981,
        'workspace_invited':   0x8b5cf6,
        'task_status_changed': 0x64748b,
    }
    color = COLOR_MAP.get(notif_type, 0x64748b)
    payload = json.dumps({'embeds': [{
        'title': title,
        'description': body,
        'color': color,
        'timestamp': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
    }]}).encode()
    req = urllib.request.Request(
        webhook_url, data=payload,
        headers={
            'Content-Type': 'application/json',
            'User-Agent': 'DiscordBot (https://discord.com/developers/docs/resources/webhook, 10)',
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=5):
            return None
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode('utf-8', errors='replace')[:300]
        except Exception:
            detail = e.reason
        msg = f'Discord HTTP {e.code}: {detail}'
        logger.warning(f'Discord send failed: {msg}')
        return msg
    except Exception as e:
        msg = str(e)
        logger.warning(f'Discord send failed: {msg}')
        return msg

def create_notification(
    user_id: str,
    notif_type: str,
    title: str,
    body: str,
    metadata: dict | None = None,
):
    """
    Persist a notification and optionally send to Discord (if configured).
    Errors are logged but never bubble up to the caller.
    """
    try:
        notif_id = f'{int(time.time() * 1000):013d}#{uuid.uuid4()}'
        now      = int(time.time())
        tbl(NOTIFICATIONS_TABLE).put_item(Item={
            'userId':         user_id,
            'notificationId': notif_id,
            'type':           notif_type,
            'title':          title,
            'body':           body,
            'metadata':       metadata or {},
            'isRead':         False,
            'createdAt':      now,
            'ttl':            now + 90 * 86400,  # auto-delete after 90 days
        })

        # Discord — requires workspaceId in metadata to look up the webhook
        ws_id = (metadata or {}).get('workspaceId')
        if ws_id:
            ds = tbl(DISCORD_SETTINGS_TABLE).get_item(
                Key={'workspaceId': ws_id}
            ).get('Item')
            if ds and ds.get('enabled') and ds.get('webhookUrl'):
                enabled_events = ds.get('events', [])
                if not enabled_events or notif_type in enabled_events:
                    _send_discord(ds['webhookUrl'], notif_type, title, body)
    except Exception as e:
        logger.warning(f'create_notification failed: {e}')

# ── WebSocket broadcast ───────────────────────────────────────────────────────
def broadcast(ws_id: str, event: dict):
    """
    Send a JSON event dict to all WebSocket connections for all members of a workspace.
    Strategy: query workspace members → query each member's connections by userId GSI.
    """
    if not WEBSOCKET_API_ID:
        return
    try:
        members = tbl(WORKSPACE_MEMBERS_TABLE).query(
            KeyConditionExpression=Key('workspaceId').eq(ws_id),
        ).get('Items', [])
        if not members:
            return

        apigw = boto3.client(
            'apigatewaymanagementapi',
            endpoint_url=f'https://{WEBSOCKET_API_ID}.execute-api.{AWS_REGION}.amazonaws.com/prod',
        )
        message   = _json(event).encode()
        conns_tbl = tbl(CONNECTIONS_TABLE)

        for member in members:
            uid = member['userId']
            user_conns = conns_tbl.query(
                IndexName='UserIdIndex',
                KeyConditionExpression=Key('userId').eq(uid),
            ).get('Items', [])
            for conn in user_conns:
                cid = conn['connectionId']
                try:
                    apigw.post_to_connection(ConnectionId=cid, Data=message)
                except apigw.exceptions.GoneException:
                    conns_tbl.delete_item(Key={'connectionId': cid})
    except Exception as e:
        logger.warning(f'WebSocket broadcast failed: {e}')

# ── Convenience ───────────────────────────────────────────────────────────────
def now_ts() -> int:
    return int(time.time())

def new_id() -> str:
    return str(uuid.uuid4())
