"""Comment CRUD for tasks (per workspace)."""
from aws_lambda_powertools.event_handler.api_gateway import Router
from pydantic import BaseModel, Field, ValidationError

from common import (
    ok, err, validation_err, tbl, get_user_id, require_membership, new_id, now_ts,
    broadcast, create_notification, Key, COMMENTS_TABLE, TASKS_TABLE, TASK_ASSIGNEES_TABLE,
)

router = Router()


class CommentBody(BaseModel):
    content: str = Field(..., min_length=1, max_length=5000)


def _get_task(ws_id: str, task_id: str) -> dict | None:
    return tbl(TASKS_TABLE).get_item(
        Key={'workspaceId': ws_id, 'taskId': task_id}
    ).get('Item')


@router.get('/workspaces/<ws_id>/tasks/<task_id>/comments')
def list_comments(ws_id: str, task_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id)
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    if not _get_task(ws_id, task_id):
        return err('Task not found', 404)

    items = tbl(COMMENTS_TABLE).query(
        KeyConditionExpression=Key('taskId').eq(task_id),
    ).get('Items', [])

    # Sort by createdAt ascending
    items.sort(key=lambda c: c.get('createdAt', 0))
    return ok({'comments': items})


@router.post('/workspaces/<ws_id>/tasks/<task_id>/comments')
def create_comment(ws_id: str, task_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='member')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    task = _get_task(ws_id, task_id)
    if not task:
        return err('Task not found', 404)

    try:
        body = CommentBody(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    item = {
        'taskId':      task_id,
        'commentId':   new_id(),
        'workspaceId': ws_id,
        'content':     body.content,
        'createdBy':   user_id,
        'createdAt':   now_ts(),
        'updatedAt':   now_ts(),
    }
    tbl(COMMENTS_TABLE).put_item(Item=item)

    # Notify task assignees (or creator) about new comment
    assignees = [i['userId'] for i in tbl(TASK_ASSIGNEES_TABLE).query(
        KeyConditionExpression=Key('taskId').eq(task_id),
    ).get('Items', [])]
    recipients = [uid for uid in assignees if uid != user_id]
    if not recipients and task.get('createdBy') and task['createdBy'] != user_id:
        recipients = [task['createdBy']]
    task_title = task.get('title', '')
    for uid in recipients:
        create_notification(
            uid, 'comment_added',
            'コメントが追加されました',
            f'「{task_title}」に新しいコメントが追加されました。',
            {'taskId': task_id, 'workspaceId': ws_id},
        )

    broadcast(ws_id, {
        'event':   'comment_created',
        'taskId':  task_id,
        'comment': item,
    })
    return ok(item, status=201)


@router.patch('/workspaces/<ws_id>/tasks/<task_id>/comments/<comment_id>')
def update_comment(ws_id: str, task_id: str, comment_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='member')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    try:
        body = CommentBody(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    # Verify the comment exists and belongs to the task
    existing = tbl(COMMENTS_TABLE).get_item(
        Key={'taskId': task_id, 'commentId': comment_id}
    ).get('Item')
    if not existing or existing.get('workspaceId') != ws_id:
        return err('Comment not found', 404)

    # Only the comment author can edit
    if existing['createdBy'] != user_id:
        return err('Cannot edit another user\'s comment', 403)

    updated = tbl(COMMENTS_TABLE).update_item(
        Key={'taskId': task_id, 'commentId': comment_id},
        UpdateExpression='SET content = :c, updatedAt = :ts',
        ExpressionAttributeValues={':c': body.content, ':ts': now_ts()},
        ReturnValues='ALL_NEW',
    )
    item = updated['Attributes']

    broadcast(ws_id, {
        'event':     'comment_updated',
        'taskId':    task_id,
        'commentId': comment_id,
        'comment':   item,
    })
    return ok(item)


@router.delete('/workspaces/<ws_id>/tasks/<task_id>/comments/<comment_id>')
def delete_comment(ws_id: str, task_id: str, comment_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        membership = require_membership(ws_id, user_id, min_role='member')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    existing = tbl(COMMENTS_TABLE).get_item(
        Key={'taskId': task_id, 'commentId': comment_id}
    ).get('Item')
    if not existing or existing.get('workspaceId') != ws_id:
        return err('Comment not found', 404)

    # Author can delete their own; admins/owners can delete any
    is_author   = existing['createdBy'] == user_id
    is_elevated = membership['role'] in ('admin', 'owner')
    if not is_author and not is_elevated:
        return err('Cannot delete another user\'s comment', 403)

    tbl(COMMENTS_TABLE).delete_item(Key={'taskId': task_id, 'commentId': comment_id})

    broadcast(ws_id, {
        'event':     'comment_deleted',
        'taskId':    task_id,
        'commentId': comment_id,
    })
    return ok({'message': 'Comment deleted'})
