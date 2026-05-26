"""Task CRUD with full feature parity: subtasks, assignees, tags, filtering, paging."""
from aws_lambda_powertools.event_handler.api_gateway import Router
from pydantic import BaseModel, Field, ValidationError, field_validator
from typing import Optional, List

from common import (
    ok, err, validation_err, tbl, get_user_id, require_membership, new_id, now_ts, broadcast,
    create_notification,
    Key, dynamodb,
    TASKS_TABLE, WORKSPACE_MEMBERS_TABLE, TASK_ASSIGNEES_TABLE, TASK_TAGS_TABLE,
    CATEGORIES_TABLE, TAGS_TABLE, USERS_TABLE, COMMENTS_TABLE,
)

router = Router()

VALID_STATUSES   = {'todo', 'in_progress', 'in_review', 'done', 'cancelled'}
VALID_PRIORITIES = {'none', 'low', 'medium', 'high', 'urgent'}
SORT_FIELDS      = {'created_at', 'due_date', 'priority', 'sort_order'}
STATUS_LABEL     = {'todo': '未着手', 'in_progress': '進行中', 'in_review': 'レビュー中', 'done': '完了', 'cancelled': 'キャンセル'}


class TaskCreate(BaseModel):
    title:       str            = Field(..., min_length=1, max_length=200)
    description: Optional[str]  = Field(None, max_length=10000)
    status:      Optional[str]  = Field('todo')
    priority:    Optional[str]  = Field('medium')
    dueDate:     Optional[int]  = Field(None, ge=0)
    reminderAt:  Optional[int]  = Field(None, ge=0)
    categoryId:  Optional[str]  = None
    parentId:    Optional[str]  = None
    tagIds:      Optional[List[str]] = Field(default_factory=list)
    assigneeIds: Optional[List[str]] = Field(default_factory=list)

    @field_validator('status')
    @classmethod
    def validate_status(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in VALID_STATUSES:
            raise ValueError(f'status must be one of {VALID_STATUSES}')
        return v

    @field_validator('priority')
    @classmethod
    def validate_priority(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in VALID_PRIORITIES:
            raise ValueError(f'priority must be one of {VALID_PRIORITIES}')
        return v


class TaskUpdate(BaseModel):
    title:       Optional[str]  = Field(None, min_length=1, max_length=200)
    description: Optional[str]  = Field(None, max_length=10000)
    status:      Optional[str]  = None
    priority:    Optional[str]  = None
    dueDate:     Optional[int]  = Field(None, ge=0)
    reminderAt:  Optional[int]  = Field(None, ge=0)
    categoryId:  Optional[str]  = None
    parentId:    Optional[str]  = None
    tagIds:      Optional[List[str]] = None
    assigneeIds: Optional[List[str]] = None

    @field_validator('status')
    @classmethod
    def validate_status(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in VALID_STATUSES:
            raise ValueError(f'status must be one of {VALID_STATUSES}')
        return v

    @field_validator('priority')
    @classmethod
    def validate_priority(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in VALID_PRIORITIES:
            raise ValueError(f'priority must be one of {VALID_PRIORITIES}')
        return v


# ── Helpers ──────────────────────────────────────────────────────────────────

def _get_task_assignees(task_id: str) -> list[dict]:
    items = tbl(TASK_ASSIGNEES_TABLE).query(
        KeyConditionExpression=Key('taskId').eq(task_id),
    ).get('Items', [])
    if not items:
        return []
    keys = [{'userId': i['userId']} for i in items]
    profiles = dynamodb.batch_get_item(
        RequestItems={USERS_TABLE: {'Keys': keys}}
    ).get('Responses', {}).get(USERS_TABLE, [])
    profile_map = {p['userId']: p for p in profiles}
    return [
        {
            'userId':      i['userId'],
            'workspaceId': i.get('workspaceId', ''),
            'displayName': profile_map.get(i['userId'], {}).get('displayName', ''),
            'email':       profile_map.get(i['userId'], {}).get('email', ''),
            'avatarUrl':   profile_map.get(i['userId'], {}).get('avatarUrl', ''),
        }
        for i in items
    ]


def _get_task_tags(task_id: str) -> list[dict]:
    items = tbl(TASK_TAGS_TABLE).query(
        KeyConditionExpression=Key('taskId').eq(task_id),
    ).get('Items', [])
    return items  # already has tagId, name, color (denormalized at write time)


def _validate_assignees(ws_id: str, assignee_ids: list[str]) -> list[str]:
    """Return only the subset of assignee_ids that are actual workspace members."""
    if not assignee_ids:
        return []
    valid = []
    for uid in assignee_ids:
        if tbl(WORKSPACE_MEMBERS_TABLE).get_item(
            Key={'workspaceId': ws_id, 'userId': uid}
        ).get('Item'):
            valid.append(uid)
    return valid


def _set_assignees(ws_id: str, task_id: str, assignee_ids: list[str], now: int):
    """Replace all assignees for a task (only workspace members are accepted)."""
    valid_ids = _validate_assignees(ws_id, assignee_ids)
    # Delete existing
    existing = tbl(TASK_ASSIGNEES_TABLE).query(
        KeyConditionExpression=Key('taskId').eq(task_id),
    ).get('Items', [])
    with tbl(TASK_ASSIGNEES_TABLE).batch_writer() as bw:
        for item in existing:
            bw.delete_item(Key={'taskId': task_id, 'userId': item['userId']})
    # Write new
    with tbl(TASK_ASSIGNEES_TABLE).batch_writer() as bw:
        for uid in valid_ids:
            bw.put_item(Item={
                'taskId':      task_id,
                'userId':      uid,
                'workspaceId': ws_id,
                'assignedAt':  now,
            })
    return valid_ids


def _set_tags(ws_id: str, task_id: str, tag_ids: list[str]):
    """Replace all tags for a task (denormalize name+color at write time)."""
    existing = tbl(TASK_TAGS_TABLE).query(
        KeyConditionExpression=Key('taskId').eq(task_id),
    ).get('Items', [])
    with tbl(TASK_TAGS_TABLE).batch_writer() as bw:
        for item in existing:
            bw.delete_item(Key={'taskId': task_id, 'tagId': item['tagId']})

    if not tag_ids:
        return

    # Batch-get tag details for denormalization
    keys = [{'workspaceId': ws_id, 'tagId': tid} for tid in tag_ids]
    tags = dynamodb.batch_get_item(
        RequestItems={TAGS_TABLE: {'Keys': keys}}
    ).get('Responses', {}).get(TAGS_TABLE, [])
    tag_map = {t['tagId']: t for t in tags}

    with tbl(TASK_TAGS_TABLE).batch_writer() as bw:
        for tid in tag_ids:
            tag = tag_map.get(tid, {})
            bw.put_item(Item={
                'taskId': task_id,
                'tagId':  tid,
                'name':   tag.get('name', ''),
                'color':  tag.get('color', '#64748b'),
            })


def _delete_related(task_id: str) -> None:
    """Delete subtasks, task_assignees, task_tags, and comments associated with a task."""
    # Cascade-delete subtasks first
    subtasks = tbl(TASKS_TABLE).query(
        IndexName='ParentIdIdx',
        KeyConditionExpression=Key('parentId').eq(task_id),
    ).get('Items', [])
    for sub in subtasks:
        _delete_related(sub['taskId'])
    if subtasks:
        with tbl(TASKS_TABLE).batch_writer() as bw:
            for sub in subtasks:
                bw.delete_item(Key={'workspaceId': sub['workspaceId'], 'taskId': sub['taskId']})

    for table_name, pk_name in [
        (TASK_ASSIGNEES_TABLE, 'userId'),
        (TASK_TAGS_TABLE,      'tagId'),
        (COMMENTS_TABLE,       'commentId'),
    ]:
        items = tbl(table_name).query(
            KeyConditionExpression=Key('taskId').eq(task_id),
        ).get('Items', [])
        if items:
            with tbl(table_name).batch_writer() as bw:
                for item in items:
                    bw.delete_item(Key={'taskId': task_id, pk_name: item[pk_name]})


def _enrich_task(task: dict) -> dict:
    """Add assignees and tags to a task dict."""
    task_id = task['taskId']
    task['assignees'] = _get_task_assignees(task_id)
    task['tags']      = _get_task_tags(task_id)
    return task


# ── List ──────────────────────────────────────────────────────────────────────

@router.get('/workspaces/<ws_id>/tasks')
def list_tasks(ws_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id)
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    qs = router.current_event.query_string_parameters or {}

    # Filters
    status_filter   = qs.get('status', '')    # comma-separated
    priority_filter = qs.get('priority', '')  # comma-separated
    category_filter = qs.get('categoryId', '')
    assignee_filter = qs.get('assignee', '')  # 'me' or user_id
    keyword         = (qs.get('q', '') or '')[:100]
    sort_by         = qs.get('sort', 'created_at')
    if sort_by not in SORT_FIELDS:
        sort_by = 'created_at'
    order    = qs.get('order', 'desc')
    try:
        page     = max(1, int(qs.get('page', '1') or '1'))
        per_page = min(100, max(1, int(qs.get('per_page', '20') or '20')))
    except (ValueError, TypeError):
        return err('page and per_page must be integers')
    parent_id    = qs.get('parentId', '')  # filter by parent (subtask list)

    # If filtering by "assigned to me", get task IDs first
    assigned_task_ids: set | None = None
    if assignee_filter:
        filter_uid = user_id if assignee_filter == 'me' else assignee_filter
        assigned_items = tbl(TASK_ASSIGNEES_TABLE).query(
            IndexName='UserWorkspaceIdx',
            KeyConditionExpression=(
                Key('userId').eq(filter_uid)
                & Key('workspaceId').eq(ws_id)
            ),
        ).get('Items', [])
        assigned_task_ids = {i['taskId'] for i in assigned_items}
        if not assigned_task_ids:
            return ok({'tasks': [], 'total': 0, 'page': page, 'perPage': per_page})

    # If filtering by parent (subtasks)
    if parent_id:
        items = [
            t for t in tbl(TASKS_TABLE).query(
                IndexName='ParentIdIdx',
                KeyConditionExpression=Key('parentId').eq(parent_id),
            ).get('Items', [])
            if t.get('workspaceId') == ws_id
        ]
    else:
        # Base query: all tasks for workspace (top-level only if no parentId filter)
        items = tbl(TASKS_TABLE).query(
            KeyConditionExpression=Key('workspaceId').eq(ws_id),
        ).get('Items', [])
        # Exclude subtasks from default list
        if not parent_id and not qs.get('includeSubtasks'):
            items = [t for t in items if not t.get('parentId')]

    # Apply filters in memory
    if status_filter:
        statuses = {s.strip() for s in status_filter.split(',')} & VALID_STATUSES
        items = [t for t in items if t.get('status') in statuses]

    if priority_filter:
        priorities = {p.strip() for p in priority_filter.split(',')} & VALID_PRIORITIES
        items = [t for t in items if t.get('priority') in priorities]

    if category_filter:
        items = [t for t in items if t.get('categoryId') == category_filter]

    if assigned_task_ids is not None:
        items = [t for t in items if t['taskId'] in assigned_task_ids]

    if keyword:
        kw = keyword.lower()
        items = [t for t in items if kw in (t.get('title') or '').lower()
                 or kw in (t.get('description') or '').lower()]

    # Sort
    PRIORITY_ORDER = {'urgent': 4, 'high': 3, 'medium': 2, 'low': 1, 'none': 0}
    reverse = (order == 'desc')
    if sort_by == 'due_date':
        items.sort(key=lambda t: t.get('dueDate') or 0, reverse=reverse)
    elif sort_by == 'priority':
        items.sort(key=lambda t: PRIORITY_ORDER.get(t.get('priority', 'medium'), 2), reverse=reverse)
    elif sort_by == 'sort_order':
        items.sort(key=lambda t: t.get('sortOrder') or 0, reverse=reverse)
    else:  # created_at
        items.sort(key=lambda t: t.get('createdAt') or 0, reverse=reverse)

    total = len(items)
    start = (page - 1) * per_page
    page_items = items[start:start + per_page]

    # Enrich with assignees and tags
    for task in page_items:
        task['assignees'] = _get_task_assignees(task['taskId'])
        task['tags']      = _get_task_tags(task['taskId'])

    return ok({'tasks': page_items, 'total': total, 'page': page, 'perPage': per_page})


# ── Create ────────────────────────────────────────────────────────────────────

@router.post('/workspaces/<ws_id>/tasks')
def create_task(ws_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='member')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    try:
        body = TaskCreate(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    # Validate cross-workspace references
    if body.categoryId:
        cat = tbl(CATEGORIES_TABLE).get_item(
            Key={'workspaceId': ws_id, 'categoryId': body.categoryId}
        ).get('Item')
        if not cat:
            return err('Category not found in this workspace')
    if body.parentId:
        parent = tbl(TASKS_TABLE).get_item(
            Key={'workspaceId': ws_id, 'taskId': body.parentId}
        ).get('Item')
        if not parent:
            return err('Parent task not found in this workspace')
        if parent.get('parentId'):
            return err('Cannot create a subtask of a subtask')

    task_id = new_id()
    now     = now_ts()
    item    = {
        'workspaceId': ws_id,
        'taskId':      task_id,
        'createdBy':   user_id,
        'title':       body.title,
        'description': body.description or '',
        'status':      body.status or 'todo',
        'priority':    body.priority or 'medium',
        'dueDate':     body.dueDate,
        'reminderAt':  body.reminderAt,
        'categoryId':  body.categoryId,
        'parentId':    body.parentId,
        'sortOrder':   now,
        'createdAt':   now,
        'updatedAt':   now,
    }
    # Remove None values (DynamoDB doesn't store None well)
    item = {k: v for k, v in item.items() if v is not None}

    tbl(TASKS_TABLE).put_item(Item=item)

    # Assignees (validates membership internally)
    assignee_ids = _set_assignees(ws_id, task_id, body.assigneeIds or [], now)

    # Tags
    _set_tags(ws_id, task_id, body.tagIds or [])

    # Notifications to new assignees
    for uid in assignee_ids:
        if uid != user_id:
            create_notification(
                uid, 'task_assigned',
                'タスクが割り当てられました',
                f'「{body.title}」があなたに割り当てられました。',
                {'taskId': task_id, 'workspaceId': ws_id},
            )

    enriched = _enrich_task({**item})
    broadcast(ws_id, {'event': 'task_created', 'task': enriched})
    return ok(enriched, status=201)


# ── Get (detail) ──────────────────────────────────────────────────────────────

@router.get('/workspaces/<ws_id>/tasks/<task_id>')
def get_task(ws_id: str, task_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id)
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    item = tbl(TASKS_TABLE).get_item(
        Key={'workspaceId': ws_id, 'taskId': task_id}
    ).get('Item')
    if not item:
        return err('Task not found', 404)

    # Subtasks — filter by workspaceId to prevent cross-workspace leakage
    subtasks = [
        t for t in tbl(TASKS_TABLE).query(
            IndexName='ParentIdIdx',
            KeyConditionExpression=Key('parentId').eq(task_id),
        ).get('Items', [])
        if t.get('workspaceId') == ws_id
    ]

    enriched = _enrich_task(item)
    enriched['subtasks'] = subtasks
    return ok(enriched)


# ── Update ────────────────────────────────────────────────────────────────────

@router.put('/workspaces/<ws_id>/tasks/<task_id>')
def update_task(ws_id: str, task_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='member')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    try:
        body = TaskUpdate(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    # Validate cross-workspace references
    if body.categoryId:
        if not tbl(CATEGORIES_TABLE).get_item(
            Key={'workspaceId': ws_id, 'categoryId': body.categoryId}
        ).get('Item'):
            return err('Category not found in this workspace')
    if body.parentId:
        parent = tbl(TASKS_TABLE).get_item(
            Key={'workspaceId': ws_id, 'taskId': body.parentId}
        ).get('Item')
        if not parent:
            return err('Parent task not found in this workspace')
        if parent.get('parentId'):
            return err('Cannot create a subtask of a subtask')
        own_subtasks = tbl(TASKS_TABLE).query(
            IndexName='ParentIdIdx',
            KeyConditionExpression=Key('parentId').eq(task_id),
        ).get('Items', [])
        if own_subtasks:
            return err('サブタスクを持つタスクはサブタスクにできません')

    if body.status == 'done':
        subtasks = tbl(TASKS_TABLE).query(
            IndexName='ParentIdIdx',
            KeyConditionExpression=Key('parentId').eq(task_id),
        ).get('Items', [])
        incomplete = [s for s in subtasks if s.get('status') not in ('done', 'cancelled')]
        if incomplete:
            return err('未完了のサブタスクがあります。すべて完了またはキャンセルにしてください。', 400)

    now  = now_ts()
    expr = 'SET updatedAt = :ts'
    vals: dict = {':ts': now}
    names: dict = {}

    FIELD_MAP = {
        'title':       ('#title', ':title', 'title'),
        'description': (None,     ':desc',  'description'),
        'status':      ('#st',    ':st',    'status'),
        'priority':    (None,     ':pri',   'priority'),
        'dueDate':     (None,     ':due',   'dueDate'),
        'reminderAt':  (None,     ':rem',   'reminderAt'),
        'categoryId':  (None,     ':cat',   'categoryId'),
        'parentId':    (None,     ':par',   'parentId'),
    }
    for attr, (alias, placeholder, col) in FIELD_MAP.items():
        val = getattr(body, attr)
        if val is not None:
            col_ref = alias if alias else col
            expr   += f', {col_ref} = {placeholder}'
            vals[placeholder] = val
            if alias:
                names[alias] = col

    # Reset reminderFired when reminderAt is explicitly updated
    if body.reminderAt is not None:
        expr += ', reminderFired = :notFired'
        vals[':notFired'] = False

    kwargs: dict = dict(
        Key={'workspaceId': ws_id, 'taskId': task_id},
        UpdateExpression=expr,
        ExpressionAttributeValues=vals,
        ReturnValues='ALL_NEW',
    )
    if names:
        kwargs['ExpressionAttributeNames'] = names

    old_status = tbl(TASKS_TABLE).get_item(
        Key={'workspaceId': ws_id, 'taskId': task_id}
    ).get('Item', {}).get('status') if body.status else None

    updated = tbl(TASKS_TABLE).update_item(**kwargs)['Attributes']

    # Update assignees if provided
    if body.assigneeIds is not None:
        # Find new assignees for notification
        existing = {i['userId'] for i in tbl(TASK_ASSIGNEES_TABLE).query(
            KeyConditionExpression=Key('taskId').eq(task_id),
        ).get('Items', [])}
        valid_new = _set_assignees(ws_id, task_id, body.assigneeIds, now)
        new_assignees = set(valid_new) - existing
        for uid in new_assignees:
            if uid != user_id:
                create_notification(
                    uid, 'task_assigned',
                    'タスクが割り当てられました',
                    f'「{updated.get("title", "")}」があなたに割り当てられました。',
                    {'taskId': task_id, 'workspaceId': ws_id},
                )

    # Notify assignees (or creator) on status change
    if body.status and body.status != old_status:
        assignees = [i['userId'] for i in tbl(TASK_ASSIGNEES_TABLE).query(
            KeyConditionExpression=Key('taskId').eq(task_id),
        ).get('Items', [])]
        recipients = [uid for uid in assignees if uid != user_id]
        if not recipients and updated.get('createdBy') and updated['createdBy'] != user_id:
            recipients = [updated['createdBy']]
        status_ja = STATUS_LABEL.get(body.status, body.status)
        for uid in recipients:
            create_notification(
                uid, 'task_status_changed',
                'ステータスが変更されました',
                f'「{updated.get("title", "")}」のステータスが「{status_ja}」に変更されました。',
                {'taskId': task_id, 'workspaceId': ws_id},
            )

    # Update tags if provided
    if body.tagIds is not None:
        _set_tags(ws_id, task_id, body.tagIds)

    enriched = _enrich_task(updated)
    broadcast(ws_id, {'event': 'task_updated', 'task': enriched})
    return ok(enriched)


# ── Delete ────────────────────────────────────────────────────────────────────

@router.delete('/workspaces/<ws_id>/tasks/<task_id>')
def delete_task(ws_id: str, task_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        membership = require_membership(ws_id, user_id, min_role='member')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    item = tbl(TASKS_TABLE).get_item(Key={'workspaceId': ws_id, 'taskId': task_id}).get('Item')
    if not item:
        return err('Task not found', 404)

    # Only task creator or admin/owner can delete
    is_creator = item.get('createdBy') == user_id
    ROLE_ORDER = {'owner': 4, 'admin': 3, 'member': 2, 'viewer': 1}
    is_admin   = ROLE_ORDER.get(membership.get('role', ''), 0) >= ROLE_ORDER['admin']
    if not is_creator and not is_admin:
        return err('Only the task creator or admins can delete this task', 403)

    tbl(TASKS_TABLE).delete_item(Key={'workspaceId': ws_id, 'taskId': task_id})

    # Clean up related records to avoid orphaned data
    _delete_related(task_id)

    broadcast(ws_id, {'event': 'task_deleted', 'taskId': task_id, 'workspaceId': ws_id})
    return ok({'message': 'Task deleted'})
