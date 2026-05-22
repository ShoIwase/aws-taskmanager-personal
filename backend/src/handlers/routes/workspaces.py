"""Workspace CRUD + dashboard."""
from aws_lambda_powertools.event_handler.api_gateway import Router
from pydantic import BaseModel, Field, ValidationError

from common import (
    ok, err, validation_err, tbl, get_user_id, require_membership, new_id, now_ts, broadcast,
    Key, Attr, dynamodb,
    WORKSPACES_TABLE, WORKSPACE_MEMBERS_TABLE, TASKS_TABLE, TASK_ASSIGNEES_TABLE,
    TASK_TAGS_TABLE, COMMENTS_TABLE, CATEGORIES_TABLE, TAGS_TABLE,
    DISCORD_SETTINGS_TABLE, NOTIFICATIONS_TABLE,
)

router = Router()


class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: str = Field('', max_length=500)


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    description: str | None = Field(None, max_length=500)


# ── Dashboard ─────────────────────────────────────────────────────────────────

@router.get('/dashboard')
def get_dashboard():
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    # All workspaces the user belongs to
    ws_memberships = tbl(WORKSPACE_MEMBERS_TABLE).query(
        IndexName='UserMembershipIndex',
        KeyConditionExpression=Key('userId').eq(user_id),
    ).get('Items', [])
    workspace_ids = [m['workspaceId'] for m in ws_memberships]

    # Tasks assigned to the user across all workspaces
    assigned_items = tbl(TASK_ASSIGNEES_TABLE).query(
        IndexName='UserWorkspaceIdx',
        KeyConditionExpression=Key('userId').eq(user_id),
    ).get('Items', [])

    # Batch-get the tasks (max 100 per call; enough for dashboard)
    my_tasks: list[dict] = []
    if assigned_items:
        keys = [{'workspaceId': a['workspaceId'], 'taskId': a['taskId']}
                for a in assigned_items[:50]]
        batch = dynamodb_batch_get(TASKS_TABLE, keys)
        # Exclude done/cancelled
        my_tasks = [t for t in batch
                    if t.get('status') not in ('done', 'cancelled')][:10]

    # Unread notifications count
    notif_resp = tbl(NOTIFICATIONS_TABLE).query(
        KeyConditionExpression=Key('userId').eq(user_id),
        FilterExpression=Attr('isRead').eq(False),
        Select='COUNT',
    )
    unread_count = notif_resp.get('Count', 0)

    # Due today
    import time
    today_end = int(time.mktime(time.strptime(
        time.strftime('%Y-%m-%d 23:59:59'), '%Y-%m-%d %H:%M:%S'
    )))
    due_today = [t for t in my_tasks if t.get('dueDate') and int(t['dueDate']) <= today_end]

    return ok({
        'stats': {
            'workspaceCount':    len(workspace_ids),
            'unreadNotifications': unread_count,
            'dueTodayCount':     len(due_today),
        },
        'myTasks': my_tasks,
    })


def dynamodb_batch_get(table_name: str, keys: list[dict]) -> list[dict]:
    if not keys:
        return []
    resp = dynamodb.batch_get_item(RequestItems={table_name: {'Keys': keys}})
    return resp.get('Responses', {}).get(table_name, [])


# ── Workspaces CRUD ──────────────────────────────────────────────────────────

@router.get('/workspaces')
def list_workspaces():
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    memberships = tbl(WORKSPACE_MEMBERS_TABLE).query(
        IndexName='UserMembershipIndex',
        KeyConditionExpression=Key('userId').eq(user_id),
    ).get('Items', [])

    if not memberships:
        return ok({'workspaces': []})

    keys = [{'workspaceId': m['workspaceId']} for m in memberships]
    workspaces = dynamodb_batch_get(WORKSPACES_TABLE, keys)

    role_map = {m['workspaceId']: m['role'] for m in memberships}
    for ws in workspaces:
        ws['role'] = role_map.get(ws['workspaceId'], 'member')

    return ok({'workspaces': sorted(workspaces, key=lambda w: w.get('createdAt', 0), reverse=True)})


@router.post('/workspaces')
def create_workspace():
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        body = WorkspaceCreate(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    ws_id = new_id()
    now   = now_ts()
    item  = {
        'workspaceId': ws_id,
        'name':        body.name,
        'description': body.description,
        'createdBy':   user_id,
        'createdAt':   now,
        'updatedAt':   now,
    }
    tbl(WORKSPACES_TABLE).put_item(Item=item)

    # Add creator as owner
    tbl(WORKSPACE_MEMBERS_TABLE).put_item(Item={
        'workspaceId': ws_id,
        'userId':      user_id,
        'role':        'owner',
        'joinedAt':    now,
    })

    return ok({**item, 'role': 'owner'}, status=201)


@router.get('/workspaces/<ws_id>')
def get_workspace(ws_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        membership = require_membership(ws_id, user_id)
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    item = tbl(WORKSPACES_TABLE).get_item(Key={'workspaceId': ws_id}).get('Item')
    if not item:
        return err('Workspace not found', 404)
    return ok({**item, 'role': membership['role']})


@router.put('/workspaces/<ws_id>')
def update_workspace(ws_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='admin')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    try:
        body = WorkspaceUpdate(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    expr      = 'SET updatedAt = :ts'
    vals      = {':ts': now_ts()}
    names     = {}
    if body.name is not None:
        expr += ', #nm = :nm'
        vals[':nm'] = body.name; names['#nm'] = 'name'
    if body.description is not None:
        expr += ', description = :desc'
        vals[':desc'] = body.description

    kwargs = dict(
        Key={'workspaceId': ws_id},
        UpdateExpression=expr,
        ExpressionAttributeValues=vals,
        ReturnValues='ALL_NEW',
    )
    if names:
        kwargs['ExpressionAttributeNames'] = names
    updated = tbl(WORKSPACES_TABLE).update_item(**kwargs)['Attributes']
    return ok(updated)


def _cascade_delete_workspace(ws_id: str) -> None:
    """Delete all data associated with a workspace."""
    # 1. All tasks (PK = workspaceId, so query is efficient)
    tasks = tbl(TASKS_TABLE).query(
        KeyConditionExpression=Key('workspaceId').eq(ws_id),
    ).get('Items', [])
    for task in tasks:
        task_id = task['taskId']
        for table_name, sk_name in [
            (TASK_ASSIGNEES_TABLE, 'userId'),
            (TASK_TAGS_TABLE,      'tagId'),
            (COMMENTS_TABLE,       'commentId'),
        ]:
            related = tbl(table_name).query(
                KeyConditionExpression=Key('taskId').eq(task_id),
            ).get('Items', [])
            if related:
                with tbl(table_name).batch_writer() as bw:
                    for item in related:
                        bw.delete_item(Key={'taskId': task_id, sk_name: item[sk_name]})
    if tasks:
        with tbl(TASKS_TABLE).batch_writer() as bw:
            for task in tasks:
                bw.delete_item(Key={'workspaceId': ws_id, 'taskId': task['taskId']})

    # 2. Members
    members = tbl(WORKSPACE_MEMBERS_TABLE).query(
        KeyConditionExpression=Key('workspaceId').eq(ws_id),
    ).get('Items', [])
    if members:
        with tbl(WORKSPACE_MEMBERS_TABLE).batch_writer() as bw:
            for m in members:
                bw.delete_item(Key={'workspaceId': ws_id, 'userId': m['userId']})

    # 3. Categories and Tags
    for table_name, sk_name in [
        (CATEGORIES_TABLE, 'categoryId'),
        (TAGS_TABLE,       'tagId'),
    ]:
        items = tbl(table_name).query(
            KeyConditionExpression=Key('workspaceId').eq(ws_id),
        ).get('Items', [])
        if items:
            with tbl(table_name).batch_writer() as bw:
                for item in items:
                    bw.delete_item(Key={'workspaceId': ws_id, sk_name: item[sk_name]})

    # 4. Discord settings
    tbl(DISCORD_SETTINGS_TABLE).delete_item(Key={'workspaceId': ws_id})


@router.delete('/workspaces/<ws_id>')
def delete_workspace(ws_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='owner')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    _cascade_delete_workspace(ws_id)
    tbl(WORKSPACES_TABLE).delete_item(Key={'workspaceId': ws_id})
    return ok({'message': 'Workspace deleted'})
