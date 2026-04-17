"""Notification list + mark-read for the authenticated user."""
import boto3
from aws_lambda_powertools.event_handler.api_gateway import Router
from pydantic import BaseModel, Field, ValidationError

from common import ok, err, validation_err, tbl, get_user_id, NOTIFICATIONS_TABLE

router = Router()


class MarkReadReq(BaseModel):
    notificationIds: list[str] = Field(..., min_length=1)
    all: bool = False


@router.get('/notifications')
def list_notifications():
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    params = router.current_event.query_string_parameters or {}
    try:
        limit = min(int(params.get('limit', 50)), 100)
    except (ValueError, TypeError):
        limit = 50

    items = tbl(NOTIFICATIONS_TABLE).query(
        KeyConditionExpression=boto3.dynamodb.conditions.Key('userId').eq(user_id),
        ScanIndexForward=False,   # newest first (sort key is createdAt)
        Limit=limit,
    ).get('Items', [])

    return ok({'notifications': items})


@router.patch('/notifications')
def mark_notifications_read():
    """Mark specific notifications as read, or all if all=true."""
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    body_raw = router.current_event.json_body or {}

    # Handle mark-all separately (no IDs needed)
    if body_raw.get('all'):
        # Query all unread and batch-update
        unread = tbl(NOTIFICATIONS_TABLE).query(
            KeyConditionExpression=boto3.dynamodb.conditions.Key('userId').eq(user_id),
            FilterExpression=boto3.dynamodb.conditions.Attr('isRead').eq(False),
        ).get('Items', [])

        table = tbl(NOTIFICATIONS_TABLE)
        with table.batch_writer() as batch:
            for n in unread:
                batch.put_item(Item={**n, 'isRead': True})

        return ok({'updated': len(unread)})

    # Mark specific IDs
    try:
        body = MarkReadReq(**body_raw)
    except ValidationError as e:
        return validation_err(e)

    updated = 0
    for nid in body.notificationIds:
        resp = tbl(NOTIFICATIONS_TABLE).get_item(
            Key={'userId': user_id, 'notificationId': nid}
        ).get('Item')
        if resp:
            tbl(NOTIFICATIONS_TABLE).update_item(
                Key={'userId': user_id, 'notificationId': nid},
                UpdateExpression='SET isRead = :t',
                ExpressionAttributeValues={':t': True},
            )
            updated += 1

    return ok({'updated': updated})
