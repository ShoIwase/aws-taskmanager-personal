"""Tag CRUD (per workspace)."""
import re
from botocore.exceptions import ClientError
from aws_lambda_powertools.event_handler.api_gateway import Router
from pydantic import BaseModel, Field, field_validator, ValidationError

from common import (
    ok, err, validation_err, tbl, get_user_id, require_membership, new_id, now_ts,
    Key, Attr, TAGS_TABLE, TASK_TAGS_TABLE,
)

router = Router()
_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{6}$')


class TagBody(BaseModel):
    name:  str = Field(..., min_length=1, max_length=50)
    color: str = Field('#64748b', min_length=7, max_length=7)

    @field_validator('color')
    @classmethod
    def validate_color(cls, v: str) -> str:
        if not _COLOR_RE.match(v):
            raise ValueError('color must be #RRGGBB')
        return v


@router.get('/workspaces/<ws_id>/tags')
def list_tags(ws_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id)
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    items = tbl(TAGS_TABLE).query(
        KeyConditionExpression=Key('workspaceId').eq(ws_id),
    ).get('Items', [])
    return ok({'tags': items})


@router.post('/workspaces/<ws_id>/tags')
def create_tag(ws_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='member')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    try:
        body = TagBody(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    item = {
        'workspaceId': ws_id,
        'tagId':       new_id(),
        'name':        body.name,
        'color':       body.color,
        'createdBy':   user_id,
        'createdAt':   now_ts(),
    }
    tbl(TAGS_TABLE).put_item(Item=item)
    return ok(item, status=201)


@router.put('/workspaces/<ws_id>/tags/<tag_id>')
def update_tag(ws_id: str, tag_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='member')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    try:
        body = TagBody(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    try:
        updated = tbl(TAGS_TABLE).update_item(
            Key={'workspaceId': ws_id, 'tagId': tag_id},
            UpdateExpression='SET #nm = :nm, color = :color',
            ConditionExpression='attribute_exists(tagId)',
            ExpressionAttributeNames={'#nm': 'name'},
            ExpressionAttributeValues={':nm': body.name, ':color': body.color},
            ReturnValues='ALL_NEW',
        )
    except ClientError as e:
        if e.response['Error']['Code'] == 'ConditionalCheckFailedException':
            return err('Tag not found', 404)
        raise
    return ok(updated['Attributes'])


@router.delete('/workspaces/<ws_id>/tags/<tag_id>')
def delete_tag(ws_id: str, tag_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='member')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    tbl(TAGS_TABLE).delete_item(Key={'workspaceId': ws_id, 'tagId': tag_id})

    # このタグを参照している TASK_TAGS エントリを削除
    task_tags = tbl(TASK_TAGS_TABLE)
    kwargs: dict = dict(
        FilterExpression=Attr('tagId').eq(tag_id),
        ProjectionExpression='taskId',
    )
    while True:
        resp = task_tags.scan(**kwargs)
        items = resp.get('Items', [])
        if items:
            with task_tags.batch_writer() as bw:
                for item in items:
                    bw.delete_item(Key={'taskId': item['taskId'], 'tagId': tag_id})
        last = resp.get('LastEvaluatedKey')
        if not last:
            break
        kwargs['ExclusiveStartKey'] = last

    return ok({'message': 'Tag deleted'})
