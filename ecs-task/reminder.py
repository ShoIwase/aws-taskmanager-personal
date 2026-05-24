"""
TaskManager Reminder Worker (ECS Fargate)

Triggered by EventBridge Cron (every hour).
- Scans DynamoDB for tasks with reminderAt <= now (and not yet reminded).
- Creates in-app notifications for each assigned user.
- Sends Discord embed notifications per workspace (if webhook configured).

Security notes:
- Discord webhook URLs are read from DynamoDB DiscordSettings table, never hard-coded.
- DynamoDB scan uses FilterExpression (server-side filtering).
- No user credentials are handled here.
"""
import json
import os
import time
import uuid
import urllib.request
import urllib.error
import logging
import boto3
from decimal import Decimal

logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
logging.getLogger().setLevel(logging.INFO)

# ── AWS clients ───────────────────────────────────────────────────────────────
dynamodb = boto3.resource('dynamodb')

# ── Environment ───────────────────────────────────────────────────────────────
TASKS_TABLE            = os.environ['TASKS_TABLE']
TASK_ASSIGNEES_TABLE   = os.environ['TASK_ASSIGNEES_TABLE']
NOTIFICATIONS_TABLE    = os.environ['NOTIFICATIONS_TABLE']
DISCORD_SETTINGS_TABLE = os.environ['DISCORD_SETTINGS_TABLE']
WORKSPACES_TABLE          = os.environ['WORKSPACES_TABLE']
WORKSPACE_MEMBERS_TABLE   = os.environ['WORKSPACE_MEMBERS_TABLE']

STATUS_LABEL = {
    'todo':        '未着手',
    'in_progress': '進行中',
    'in_review':   'レビュー中',
    'done':        '完了',
    'cancelled':   'キャンセル',
}
# How many seconds ahead for dueDate-based notifications (default: 24 h)
NOTIFY_WINDOW_SECONDS = int(os.environ.get('NOTIFY_WINDOW_SECONDS', str(24 * 3600)))
APP_URL               = os.environ.get('APP_URL', '').rstrip('/')
# TTL for in-app notifications: 90 days
NOTIF_TTL_SECONDS     = 90 * 24 * 3600


def _int(val) -> int:
    return int(val) if isinstance(val, Decimal) else val


# ── Task query ────────────────────────────────────────────────────────────────

def get_reminder_tasks(now: int) -> list[dict]:
    """
    Return tasks whose reminderAt <= now and are not done/cancelled.
    We update reminderAt to 0 after notifying to prevent duplicate sends.
    """
    table = dynamodb.Table(TASKS_TABLE)
    expr  = boto3.dynamodb.conditions
    items: list[dict] = []
    kwargs = dict(
        FilterExpression=(
            expr.Attr('reminderAt').gt(0)
            & expr.Attr('reminderAt').lte(now)
            & expr.Attr('status').is_in(['todo', 'in_progress', 'in_review'])
            & (expr.Attr('reminderFired').not_exists() | expr.Attr('reminderFired').ne(True))
        ),
    )
    while True:
        resp = table.scan(**kwargs)
        items.extend(resp.get('Items', []))
        last = resp.get('LastEvaluatedKey')
        if not last:
            break
        kwargs['ExclusiveStartKey'] = last
    return items


def get_overdue_tasks(now: int) -> list[dict]:
    """Return tasks past their dueDate that haven't been notified in the last 24h."""
    table = dynamodb.Table(TASKS_TABLE)
    expr  = boto3.dynamodb.conditions
    items: list[dict] = []
    kwargs = dict(
        FilterExpression=(
            expr.Attr('dueDate').gt(0)
            & expr.Attr('dueDate').lt(now)
            & expr.Attr('status').is_in(['todo', 'in_progress', 'in_review'])
            & (
                expr.Attr('overdueNotifiedAt').not_exists()
                | expr.Attr('overdueNotifiedAt').lt(now - 86400)
            )
        ),
    )
    while True:
        resp = table.scan(**kwargs)
        items.extend(resp.get('Items', []))
        last = resp.get('LastEvaluatedKey')
        if not last:
            break
        kwargs['ExclusiveStartKey'] = last
    return items


def set_overdue_notified(workspace_id: str, task_id: str, now: int) -> None:
    dynamodb.Table(TASKS_TABLE).update_item(
        Key={'workspaceId': workspace_id, 'taskId': task_id},
        UpdateExpression='SET overdueNotifiedAt = :ts',
        ExpressionAttributeValues={':ts': now},
    )


def get_due_soon_tasks(now: int, window: int) -> list[dict]:
    """Return tasks due within [now, now+window] (for Discord summary)."""
    table = dynamodb.Table(TASKS_TABLE)
    expr  = boto3.dynamodb.conditions
    items: list[dict] = []
    kwargs = dict(
        FilterExpression=(
            expr.Attr('dueDate').between(now, now + window)
            & expr.Attr('status').is_in(['todo', 'in_progress', 'in_review'])
        ),
    )
    while True:
        resp = table.scan(**kwargs)
        items.extend(resp.get('Items', []))
        last = resp.get('LastEvaluatedKey')
        if not last:
            break
        kwargs['ExclusiveStartKey'] = last
    return items


# ── In-app notifications ──────────────────────────────────────────────────────

def get_assignees(workspace_id: str, task_id: str) -> list[str]:
    """Return list of userId assigned to the task."""
    resp = dynamodb.Table(TASK_ASSIGNEES_TABLE).query(
        KeyConditionExpression=boto3.dynamodb.conditions.Key('taskId').eq(task_id),
    )
    return [item['userId'] for item in resp.get('Items', [])]


def get_workspace_member_ids(workspace_id: str) -> set[str]:
    """Return set of userId who are current members of the workspace."""
    resp = dynamodb.Table(WORKSPACE_MEMBERS_TABLE).query(
        KeyConditionExpression=boto3.dynamodb.conditions.Key('workspaceId').eq(workspace_id),
    )
    return {item['userId'] for item in resp.get('Items', [])}


def create_notification(user_id: str, title: str, body: str, metadata: dict) -> None:
    now = int(time.time())
    dynamodb.Table(NOTIFICATIONS_TABLE).put_item(Item={
        'userId':         user_id,
        'notificationId': str(uuid.uuid4()),
        'type':           'reminder',
        'title':          title,
        'body':           body,
        'metadata':       {k: str(v) for k, v in metadata.items()},
        'isRead':         False,
        'createdAt':      now,
        'ttl':            now + NOTIF_TTL_SECONDS,
    })


def clear_reminder(workspace_id: str, task_id: str) -> None:
    """Mark reminderFired=True to prevent re-sending (reminderAt kept for display)."""
    dynamodb.Table(TASKS_TABLE).update_item(
        Key={'workspaceId': workspace_id, 'taskId': task_id},
        UpdateExpression='SET reminderFired = :fired',
        ExpressionAttributeValues={':fired': True},
    )


# ── Discord notifications ─────────────────────────────────────────────────────

def get_workspace(workspace_id: str) -> dict | None:
    return dynamodb.Table(WORKSPACES_TABLE).get_item(
        Key={'workspaceId': workspace_id}
    ).get('Item')


def get_workspace_name(workspace_id: str) -> str:
    item = get_workspace(workspace_id)
    return item.get('name', workspace_id) if item else workspace_id


def get_discord_settings(workspace_id: str) -> dict | None:
    item = dynamodb.Table(DISCORD_SETTINGS_TABLE).get_item(
        Key={'workspaceId': workspace_id}
    ).get('Item')
    if not item or not item.get('enabled') or not item.get('webhookUrl'):
        return None
    return item


def send_discord_embed(webhook_url: str, title: str, description: str, color: int = 0xf57c00, url: str | None = None) -> None:
    embed: dict = {'title': title, 'description': description, 'color': color}
    if url:
        embed['url'] = url
    payload = json.dumps({'embeds': [embed]}).encode()
    req = urllib.request.Request(
        webhook_url,
        data=payload,
        headers={
            'Content-Type': 'application/json',
            'User-Agent': 'DiscordBot (https://discord.com/developers/docs/resources/webhook, 10)',
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:  # nosec — internal call
            if resp.status not in (200, 204):
                logger.warning('Discord returned unexpected status %d', resp.status)
    except urllib.error.HTTPError as exc:
        logger.error('Discord webhook HTTP error: %s', exc)


# ── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    now = int(time.time())
    logger.info('Reminder worker started. now=%d', now)

    # ── 1. Process reminderAt tasks ────────────────────────────────────────────
    try:
        reminder_tasks = get_reminder_tasks(now)
    except Exception:
        logger.exception('Failed to query reminder tasks')
        raise

    logger.info('Found %d reminder task(s)', len(reminder_tasks))

    for task in reminder_tasks:
        ws_id   = task['workspaceId']
        task_id = task['taskId']

        ws_item = get_workspace(ws_id)
        if not ws_item:
            logger.info('Workspace %s no longer exists, skipping reminder for task %s', ws_id, task_id)
            try:
                clear_reminder(ws_id, task_id)
            except Exception:
                pass
            continue

        title   = task.get('title', '(タイトルなし)')
        due_ts  = _int(task.get('dueDate', 0))
        due_str = time.strftime('%Y-%m-%d', time.gmtime(due_ts)) if due_ts else '未設定'
        status_label = STATUS_LABEL.get(task.get('status', ''), task.get('status', ''))
        ws_name = ws_item.get('name', ws_id)

        # In-app notifications for each assignee (fall back to creator if none assigned)
        assignees = get_assignees(ws_id, task_id) or ([task['createdBy']] if task.get('createdBy') else [])
        for uid in assignees:
            try:
                create_notification(
                    uid,
                    f'リマインダー: {title}',
                    f'期限: {due_str}  ステータス: {status_label}',
                    {'workspaceId': ws_id, 'taskId': task_id},
                )
            except Exception:
                logger.exception('Failed to create notification for user %s', uid)

        # Discord notification for the workspace
        try:
            ds = get_discord_settings(ws_id)
            if ds:
                events = ds.get('events', [])
                if not events or 'task_reminder' in events:
                    task_url = f'{APP_URL}/workspaces/{ws_id}/tasks/{task_id}' if APP_URL else None
                    send_discord_embed(
                        ds['webhookUrl'],
                        f'⏰ リマインダー: {title}',
                        f'**期限**: {due_str}\n**ステータス**: {status_label}\n**ワークスペース**: {ws_name}',
                        color=0xf57c00,
                        url=task_url,
                    )
        except Exception:
            logger.exception('Discord notification failed for workspace %s', ws_id)

        # Clear the reminderAt so it doesn't fire again
        try:
            clear_reminder(ws_id, task_id)
        except Exception:
            logger.exception('Failed to clear reminderAt for task %s', task_id)

    # ── 2. Discord due-soon digest (separate from reminder) ────────────────────
    try:
        due_tasks = get_due_soon_tasks(now, NOTIFY_WINDOW_SECONDS)
    except Exception:
        logger.exception('Failed to query due-soon tasks')
        return

    if not due_tasks:
        logger.info('No upcoming tasks for due-soon digest.')
        return

    logger.info('Found %d due-soon task(s)', len(due_tasks))

    # Group by workspace
    by_ws: dict[str, list[dict]] = {}
    for task in due_tasks:
        ws_id = task['workspaceId']
        by_ws.setdefault(ws_id, []).append(task)

    for ws_id, ws_tasks in by_ws.items():
        try:
            ws_item = get_workspace(ws_id)
            if not ws_item:
                logger.info('Workspace %s no longer exists, skipping due-soon digest', ws_id)
                continue

            ds = get_discord_settings(ws_id)
            if not ds:
                continue
            events = ds.get('events', [])
            if events and 'task_due_soon' not in events:
                continue

            # 前回送信から NOTIFY_WINDOW_SECONDS 未満なら重複送信しない
            last_sent = _int(ds.get('dueSoonNotifiedAt', 0))
            if now - last_sent < NOTIFY_WINDOW_SECONDS:
                logger.info('Due-soon digest already sent %ds ago for workspace %s, skipping', now - last_sent, ws_id)
                continue

            ws_name = ws_item.get('name', ws_id)
            lines = []
            for t in ws_tasks[:20]:
                due_ts  = _int(t.get('dueDate', 0))
                due_str = time.strftime('%Y-%m-%d', time.gmtime(due_ts)) if due_ts else '未設定'
                s_label = STATUS_LABEL.get(t.get('status', ''), t.get('status', ''))
                lines.append(f"• **{t.get('title', '')}** — 期限 {due_str}（{s_label}）")

            description = '\n'.join(lines)
            if len(by_ws[ws_id]) > 20:
                description += f'\n…他 {len(by_ws[ws_id]) - 20} 件'

            ws_url = f'{APP_URL}/workspaces/{ws_id}' if APP_URL else None
            send_discord_embed(
                ds['webhookUrl'],
                f'📋 期限が近いタスク一覧 — {ws_name}',
                description,
                color=0x1976d2,
                url=ws_url,
            )

            # 送信済み時刻を記録
            dynamodb.Table(DISCORD_SETTINGS_TABLE).update_item(
                Key={'workspaceId': ws_id},
                UpdateExpression='SET dueSoonNotifiedAt = :ts',
                ExpressionAttributeValues={':ts': now},
            )
        except Exception:
            logger.exception('Discord due-soon digest failed for workspace %s', ws_id)

    # ── 3. Overdue task notifications ─────────────────────────────────────────
    try:
        overdue_tasks = get_overdue_tasks(now)
    except Exception:
        logger.exception('Failed to query overdue tasks')
        overdue_tasks = []

    logger.info('Found %d overdue task(s)', len(overdue_tasks))

    for task in overdue_tasks:
        ws_id   = task['workspaceId']
        task_id = task['taskId']

        ws_item = get_workspace(ws_id)
        if not ws_item:
            logger.info('Workspace %s no longer exists, silencing overdue for task %s', ws_id, task_id)
            try:
                # 10年先にセットして事実上永続サイレンス
                set_overdue_notified(ws_id, task_id, now + 10 * 365 * 86400)
            except Exception:
                pass
            continue

        title   = task.get('title', '(タイトルなし)')
        due_ts  = _int(task.get('dueDate', 0))
        due_str = time.strftime('%Y-%m-%d', time.gmtime(due_ts)) if due_ts else '未設定'
        status_label = STATUS_LABEL.get(task.get('status', ''), task.get('status', ''))
        ws_name = ws_item.get('name', ws_id)

        # ワークスペースのメンバーのみ通知（退出済みユーザーを除外）
        try:
            member_ids = get_workspace_member_ids(ws_id)
        except Exception:
            logger.exception('Failed to get members for workspace %s', ws_id)
            member_ids = None

        candidates = get_assignees(ws_id, task_id) or ([task['createdBy']] if task.get('createdBy') else [])
        assignees = [uid for uid in candidates if member_ids is None or uid in member_ids]

        if not assignees:
            logger.info('No active members to notify for task %s, skipping', task_id)
            try:
                set_overdue_notified(ws_id, task_id, now)
            except Exception:
                pass
            continue

        for uid in assignees:
            try:
                create_notification(
                    uid,
                    f'期限リマインダー: {title}',
                    f'期限 {due_str} が過ぎています。ステータス: {status_label}',
                    {'workspaceId': ws_id, 'taskId': task_id},
                )
            except Exception:
                logger.exception('Failed to create overdue notification for user %s', uid)

        # Discord
        try:
            ds = get_discord_settings(ws_id)
            if ds:
                events = ds.get('events', [])
                if not events or 'task_overdue' in events:
                    task_url = f'{APP_URL}/workspaces/{ws_id}/tasks/{task_id}' if APP_URL else None
                    send_discord_embed(
                        ds['webhookUrl'],
                        f'⏰ 期限リマインダー: {title}',
                        f'**期限**: {due_str}\n**ステータス**: {status_label}\n**ワークスペース**: {ws_name}',
                        color=0xf59e0b,
                        url=task_url,
                    )
        except Exception:
            logger.exception('Discord overdue notification failed for workspace %s', ws_id)

        try:
            set_overdue_notified(ws_id, task_id, now)
        except Exception:
            logger.exception('Failed to set overdueNotifiedAt for task %s', task_id)

    logger.info('Reminder worker finished.')


def lambda_handler(event, context):
    main()


if __name__ == '__main__':
    main()
