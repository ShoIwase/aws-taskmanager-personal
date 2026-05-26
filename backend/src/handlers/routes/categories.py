"""Category CRUD (per workspace)."""
import re
from botocore.exceptions import ClientError
from aws_lambda_powertools.event_handler.api_gateway import Router
from pydantic import BaseModel, Field, field_validator, ValidationError

from common import (
    ok, err, validation_err, tbl, get_user_id, require_membership, new_id, now_ts,
    Key, Attr, CATEGORIES_TABLE, TASKS_TABLE,
)

router = Router()
_COLOR_RE = re.compile(r'^#[0-9a-fA-F]{6}$')


class CategoryBody(BaseModel):
    name:  str = Field(..., min_length=1, max_length=50)
    color: str = Field('#6366f1', min_length=7, max_length=7)

    @field_validator('color')
    @classmethod
    def validate_color(cls, v: str) -> str:
        if not _COLOR_RE.match(v):
            raise ValueError('color must be #RRGGBB')
        return v


@router.get('/workspaces/<ws_id>/categories')
def list_categories(ws_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id)
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    items = tbl(CATEGORIES_TABLE).query(
        KeyConditionExpression=Key('workspaceId').eq(ws_id),
    ).get('Items', [])
    return ok({'categories': items})


@router.post('/workspaces/<ws_id>/categories')
def create_category(ws_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='member')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    try:
        body = CategoryBody(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    item = {
        'workspaceId': ws_id,
        'categoryId':  new_id(),
        'name':        body.name,
        'color':       body.color,
        'createdBy':   user_id,
        'createdAt':   now_ts(),
    }
    tbl(CATEGORIES_TABLE).put_item(Item=item)
    return ok(item, status=201)


@router.put('/workspaces/<ws_id>/categories/<cat_id>')
def update_category(ws_id: str, cat_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='member')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    try:
        body = CategoryBody(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    try:
        updated = tbl(CATEGORIES_TABLE).update_item(
            Key={'workspaceId': ws_id, 'categoryId': cat_id},
            UpdateExpression='SET #nm = :nm, color = :color',
            ConditionExpression='attribute_exists(categoryId)',
            ExpressionAttributeNames={'#nm': 'name'},
            ExpressionAttributeValues={':nm': body.name, ':color': body.color},
            ReturnValues='ALL_NEW',
        )
    except ClientError as e:
        if e.response['Error']['Code'] == 'ConditionalCheckFailedException':
            return err('Category not found', 404)
        raise
    return ok(updated['Attributes'])


@router.delete('/workspaces/<ws_id>/categories/<cat_id>')
def delete_category(ws_id: str, cat_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='member')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    tbl(CATEGORIES_TABLE).delete_item(Key={'workspaceId': ws_id, 'categoryId': cat_id})

    # このカテゴリを参照しているタスクの categoryId を削除
    tasks_table = tbl(TASKS_TABLE)
    kwargs: dict = dict(
        KeyConditionExpression=Key('workspaceId').eq(ws_id),
        FilterExpression=Attr('categoryId').eq(cat_id),
        ProjectionExpression='taskId',
    )
    while True:
        resp = tasks_table.query(**kwargs)
        for item in resp.get('Items', []):
            tasks_table.update_item(
                Key={'workspaceId': ws_id, 'taskId': item['taskId']},
                UpdateExpression='REMOVE categoryId',
            )
        last = resp.get('LastEvaluatedKey')
        if not last:
            break
        kwargs['ExclusiveStartKey'] = last

    return ok({'message': 'Category deleted'})
