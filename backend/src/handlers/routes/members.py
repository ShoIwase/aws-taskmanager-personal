"""Workspace member management (invite / role change / remove)."""
from aws_lambda_powertools.event_handler.api_gateway import Router
from pydantic import BaseModel, EmailStr, Field, ValidationError

from common import (
    ok, err, validation_err, tbl, get_user_id, get_membership, require_membership,
    new_id, now_ts, create_notification,
    Key, dynamodb,
    WORKSPACE_MEMBERS_TABLE, USERS_TABLE, COGNITO_USER_POOL_ID,
    TASK_ASSIGNEES_TABLE,
    ROLE_ORDER, cognito,
)

router = Router()


class InviteReq(BaseModel):
    email: EmailStr
    role: str = Field('member', pattern='^(admin|member|viewer)$')


class UpdateRoleReq(BaseModel):
    role: str = Field(..., pattern='^(admin|member|viewer)$')


def _get_user_by_email(email: str) -> dict | None:
    """Look up a Cognito user by email and return the profile from USERS_TABLE."""
    try:
        # Strip any double-quote characters before embedding in filter string.
        # Pydantic EmailStr already rejects them, but defence-in-depth.
        safe_email = email.replace('"', '').replace('\\', '')
        resp = cognito.list_users(
            UserPoolId=COGNITO_USER_POOL_ID,
            Filter=f'email = "{safe_email}"',
            Limit=1,
        )
        users = resp.get('Users', [])
        if not users:
            return None
        # Cognito Username is the sub (user ID) for email-based pools
        attrs = {a['Name']: a['Value'] for a in users[0].get('Attributes', [])}
        user_id = attrs.get('sub')
        if not user_id:
            return None
        return tbl(USERS_TABLE).get_item(Key={'userId': user_id}).get('Item')
    except Exception:
        return None


@router.get('/workspaces/<ws_id>/members')
def list_members(ws_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id)
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    memberships = tbl(WORKSPACE_MEMBERS_TABLE).query(
        KeyConditionExpression=Key('workspaceId').eq(ws_id),
    ).get('Items', [])

    if not memberships:
        return ok({'members': []})

    # Enrich with user profile
    keys = [{'userId': m['userId']} for m in memberships]
    profiles_resp = dynamodb.batch_get_item(
        RequestItems={USERS_TABLE: {'Keys': keys}}
    )
    profiles = {p['userId']: p for p in profiles_resp.get('Responses', {}).get(USERS_TABLE, [])}

    members = []
    for m in memberships:
        profile = profiles.get(m['userId'], {})
        members.append({
            'userId':      m['userId'],
            'workspaceId': ws_id,
            'role':        m['role'],
            'joinedAt':    m.get('joinedAt', 0),
            'displayName': profile.get('displayName', ''),
            'email':       profile.get('email', ''),
            'avatarUrl':   profile.get('avatarUrl', ''),
        })
    return ok({'members': members})


@router.post('/workspaces/<ws_id>/members')
def invite_member(ws_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='admin')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    try:
        body = InviteReq(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    target = _get_user_by_email(body.email)
    if not target:
        return err('User with this email not found', 404)

    target_id = target['userId']

    # Prevent duplicate membership
    if get_membership(ws_id, target_id):
        return err('User is already a member', 409)

    now = now_ts()
    tbl(WORKSPACE_MEMBERS_TABLE).put_item(Item={
        'workspaceId': ws_id,
        'userId':      target_id,
        'role':        body.role,
        'invitedBy':   user_id,
        'joinedAt':    now,
    })

    create_notification(
        target_id, 'workspace_invited',
        'ワークスペースに招待されました',
        f'ロール「{body.role}」として追加されました。',
        {'workspaceId': ws_id},
    )
    return ok({'message': 'Member invited', 'userId': target_id, 'role': body.role}, status=201)


@router.put('/workspaces/<ws_id>/members/<member_id>')
def update_member_role(ws_id: str, member_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        requester = require_membership(ws_id, user_id, min_role='admin')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    try:
        body = UpdateRoleReq(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    target = get_membership(ws_id, member_id)
    if not target:
        return err('Member not found', 404)

    # Only owner can change admin roles; admins can change member/viewer
    if target['role'] == 'owner':
        return err('Cannot change owner role', 403)
    if target['role'] == 'admin' and requester['role'] != 'owner':
        return err('Only owner can demote admins', 403)

    tbl(WORKSPACE_MEMBERS_TABLE).update_item(
        Key={'workspaceId': ws_id, 'userId': member_id},
        UpdateExpression='SET #r = :r',
        ExpressionAttributeNames={'#r': 'role'},
        ExpressionAttributeValues={':r': body.role},
    )
    return ok({'userId': member_id, 'role': body.role})


@router.delete('/workspaces/<ws_id>/members/<member_id>')
def remove_member(ws_id: str, member_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        requester = require_membership(ws_id, user_id, min_role='member')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    target = get_membership(ws_id, member_id)
    if not target:
        return err('Member not found', 404)

    # Users can remove themselves; admins can remove member/viewer; owners can remove anyone
    is_self    = (user_id == member_id)
    req_rank   = ROLE_ORDER.get(requester['role'], 0)
    tgt_rank   = ROLE_ORDER.get(target['role'], 0)

    if not is_self and req_rank <= tgt_rank:
        return err('Insufficient permissions to remove this member', 403)
    if target['role'] == 'owner' and not is_self:
        return err('Cannot remove the workspace owner', 403)

    tbl(WORKSPACE_MEMBERS_TABLE).delete_item(Key={'workspaceId': ws_id, 'userId': member_id})

    # このユーザーのワークスペース内タスクアサインを削除
    assignments = tbl(TASK_ASSIGNEES_TABLE).query(
        IndexName='UserWorkspaceIdx',
        KeyConditionExpression=Key('userId').eq(member_id),
    ).get('Items', [])
    ws_assignments = [a for a in assignments if a.get('workspaceId') == ws_id]
    if ws_assignments:
        with tbl(TASK_ASSIGNEES_TABLE).batch_writer() as bw:
            for a in ws_assignments:
                bw.delete_item(Key={'taskId': a['taskId'], 'userId': member_id})

    return ok({'message': 'Member removed'})
