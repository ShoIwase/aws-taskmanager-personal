"""
P0 Security regression tests.

Each test is a regression guard for a vulnerability fix.
All AWS calls go to moto (no real credentials needed).
"""
import json

import pytest

from tests.conftest import make_event


# ── Import app once at collection time (env vars already set by conftest.py) ──
from src.handlers import rest_api


class TestCrossWorkspaceCategoryId:
    """T-6: categoryId must belong to the same workspace."""

    def test_create_task_with_foreign_category_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-a', 'user-owner')
        aws_env.seed_workspace('ws-b', 'user-owner')
        aws_env.seed_category('ws-b', 'cat-b', 'Other WS Cat')

        event = make_event(
            'POST', '/workspaces/ws-a/tasks',
            path_params={'ws_id': 'ws-a'},
            body={'title': 'Test', 'categoryId': 'cat-b'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400
        assert 'Category' in json.loads(resp['body']).get('error', '')

    def test_create_task_with_own_category_succeeds(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-a', 'user-owner')
        aws_env.seed_category('ws-a', 'cat-a', 'Own WS Cat')

        event = make_event(
            'POST', '/workspaces/ws-a/tasks',
            path_params={'ws_id': 'ws-a'},
            body={'title': 'Test', 'categoryId': 'cat-a'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 201

    def test_update_task_with_foreign_category_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-a', 'user-owner')
        aws_env.seed_workspace('ws-b', 'user-owner')
        aws_env.seed_category('ws-b', 'cat-b', 'Other WS Cat')
        task = aws_env.seed_task('ws-a', 'task-1', 'user-owner')

        event = make_event(
            'PUT', '/workspaces/ws-a/tasks/task-1',
            path_params={'ws_id': 'ws-a', 'task_id': 'task-1'},
            body={'categoryId': 'cat-b'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400


class TestCrossWorkspaceParentId:
    """T-7: parentId must belong to the same workspace."""

    def test_create_subtask_with_foreign_parent_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-a', 'user-owner')
        aws_env.seed_workspace('ws-b', 'user-owner')
        aws_env.seed_task('ws-b', 'task-parent', 'user-owner')

        event = make_event(
            'POST', '/workspaces/ws-a/tasks',
            path_params={'ws_id': 'ws-a'},
            body={'title': 'Sub', 'parentId': 'task-parent'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400
        assert 'Parent' in json.loads(resp['body']).get('error', '')

    def test_create_subtask_with_own_parent_succeeds(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-a', 'user-owner')
        aws_env.seed_task('ws-a', 'task-parent', 'user-owner')

        event = make_event(
            'POST', '/workspaces/ws-a/tasks',
            path_params={'ws_id': 'ws-a'},
            body={'title': 'Sub', 'parentId': 'task-parent'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 201

    def test_update_task_with_foreign_parent_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-a', 'user-owner')
        aws_env.seed_workspace('ws-b', 'user-owner')
        aws_env.seed_task('ws-b', 'task-parent', 'user-owner')
        aws_env.seed_task('ws-a', 'task-child', 'user-owner')

        event = make_event(
            'PUT', '/workspaces/ws-a/tasks/task-child',
            path_params={'ws_id': 'ws-a', 'task_id': 'task-child'},
            body={'parentId': 'task-parent'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400


class TestNonMemberAssignees:
    """T-8: Assigning non-members must be silently ignored (not written to DB)."""

    def test_assign_non_member_is_silently_dropped(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-outsider')
        aws_env.seed_workspace('ws-a', 'user-owner')

        event = make_event(
            'POST', '/workspaces/ws-a/tasks',
            path_params={'ws_id': 'ws-a'},
            body={'title': 'Task', 'assigneeIds': ['user-outsider']},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 201
        body = json.loads(resp['body'])
        # Outsider must not appear in assignees
        assert not any(a['userId'] == 'user-outsider' for a in body.get('assignees', []))

    def test_assign_workspace_member_is_accepted(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-member')
        aws_env.seed_workspace('ws-a', 'user-owner')
        aws_env.seed_member('ws-a', 'user-member', 'member')

        event = make_event(
            'POST', '/workspaces/ws-a/tasks',
            path_params={'ws_id': 'ws-a'},
            body={'title': 'Task', 'assigneeIds': ['user-member']},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 201
        body = json.loads(resp['body'])
        assert any(a['userId'] == 'user-member' for a in body.get('assignees', []))

    def test_mix_member_and_non_member_only_member_stored(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-member')
        aws_env.seed_user('user-outsider')
        aws_env.seed_workspace('ws-a', 'user-owner')
        aws_env.seed_member('ws-a', 'user-member', 'member')

        event = make_event(
            'POST', '/workspaces/ws-a/tasks',
            path_params={'ws_id': 'ws-a'},
            body={'title': 'Task', 'assigneeIds': ['user-member', 'user-outsider']},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 201
        body = json.loads(resp['body'])
        assignee_ids = [a['userId'] for a in body.get('assignees', [])]
        assert 'user-member' in assignee_ids
        assert 'user-outsider' not in assignee_ids


class TestNonIntegerPageParam:
    """T-15: Non-integer page/per_page params must return 400."""

    def test_non_integer_page_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-a', 'user-owner')

        event = make_event(
            'GET', '/workspaces/ws-a/tasks',
            path_params={'ws_id': 'ws-a'},
            qs={'page': 'abc'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400

    def test_non_integer_per_page_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-a', 'user-owner')

        event = make_event(
            'GET', '/workspaces/ws-a/tasks',
            path_params={'ws_id': 'ws-a'},
            qs={'per_page': 'lots'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400

    def test_per_page_clamped_to_100(self, aws_env):
        """SEC-10: per_page=9999 must be clamped silently to 100."""
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-a', 'user-owner')

        event = make_event(
            'GET', '/workspaces/ws-a/tasks',
            path_params={'ws_id': 'ws-a'},
            qs={'per_page': '9999'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        body = json.loads(resp['body'])
        assert body['perPage'] == 100


class TestCascadeDelete:
    """T-24: Deleting a task must also remove task_assignees, task_tags, comments."""

    def _create_task_via_api(self, aws_env, ws_id, user_id, title='Task'):
        event = make_event(
            'POST', f'/workspaces/{ws_id}/tasks',
            path_params={'ws_id': ws_id},
            body={'title': title},
            user_id=user_id,
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 201
        return json.loads(resp['body'])['taskId']

    def test_delete_task_removes_assignees(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-member')
        aws_env.seed_workspace('ws-a', 'user-owner')
        aws_env.seed_member('ws-a', 'user-member', 'member')

        # Create task with assignee
        task_id = self._create_task_via_api(aws_env, 'ws-a', 'user-owner')
        # Manually add assignee record
        aws_env.tbl('TaskManager-TaskAssignees-test').put_item(Item={
            'taskId': task_id, 'userId': 'user-member', 'workspaceId': 'ws-a',
            'assignedAt': 0,
        })

        # Delete
        event = make_event(
            'DELETE', f'/workspaces/ws-a/tasks/{task_id}',
            path_params={'ws_id': 'ws-a', 'task_id': task_id},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200

        # Verify assignee row removed
        import boto3
        rows = aws_env.tbl('TaskManager-TaskAssignees-test').query(
            KeyConditionExpression=boto3.dynamodb.conditions.Key('taskId').eq(task_id),
        ).get('Items', [])
        assert rows == []

    def test_delete_task_removes_comments(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-a', 'user-owner')
        task_id = self._create_task_via_api(aws_env, 'ws-a', 'user-owner')

        # Add a comment directly
        aws_env.tbl('TaskManager-Comments-test').put_item(Item={
            'taskId': task_id, 'commentId': 'cmt-1', 'workspaceId': 'ws-a',
            'content': 'hello', 'createdBy': 'user-owner',
            'createdAt': 0, 'updatedAt': 0,
        })

        event = make_event(
            'DELETE', f'/workspaces/ws-a/tasks/{task_id}',
            path_params={'ws_id': 'ws-a', 'task_id': task_id},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200

        import boto3
        rows = aws_env.tbl('TaskManager-Comments-test').query(
            KeyConditionExpression=boto3.dynamodb.conditions.Key('taskId').eq(task_id),
        ).get('Items', [])
        assert rows == []

    def test_delete_task_removes_tags(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-a', 'user-owner')
        task_id = self._create_task_via_api(aws_env, 'ws-a', 'user-owner')

        aws_env.tbl('TaskManager-TaskTags-test').put_item(Item={
            'taskId': task_id, 'tagId': 'tag-1', 'name': 'Bug', 'color': '#f00',
        })

        event = make_event(
            'DELETE', f'/workspaces/ws-a/tasks/{task_id}',
            path_params={'ws_id': 'ws-a', 'task_id': task_id},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200

        import boto3
        rows = aws_env.tbl('TaskManager-TaskTags-test').query(
            KeyConditionExpression=boto3.dynamodb.conditions.Key('taskId').eq(task_id),
        ).get('Items', [])
        assert rows == []


class TestCrossWorkspaceAccess:
    """SEC-1/2/3: Users cannot access resources in workspaces they don't belong to."""

    def test_sec2_get_task_from_foreign_workspace_returns_403(self, aws_env):
        """SEC-2: GET task from workspace user doesn't belong to → 403."""
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-attacker')
        aws_env.seed_workspace('ws-victim', 'user-owner')
        aws_env.seed_task('ws-victim', 'task-1', 'user-owner')

        event = make_event(
            'GET', '/workspaces/ws-victim/tasks/task-1',
            path_params={'ws_id': 'ws-victim', 'task_id': 'task-1'},
            user_id='user-attacker',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_sec3_delete_comment_in_foreign_workspace_returns_403(self, aws_env):
        """SEC-3: DELETE comment in workspace user doesn't belong to → 403."""
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-attacker')
        aws_env.seed_workspace('ws-victim', 'user-owner')
        aws_env.seed_task('ws-victim', 'task-1', 'user-owner')
        aws_env.tbl('TaskManager-Comments-test').put_item(Item={
            'taskId': 'task-1', 'commentId': 'cmt-1', 'workspaceId': 'ws-victim',
            'content': 'secret', 'createdBy': 'user-owner',
            'createdAt': 0, 'updatedAt': 0,
        })

        event = make_event(
            'DELETE', '/workspaces/ws-victim/tasks/task-1/comments/cmt-1',
            path_params={
                'ws_id': 'ws-victim', 'task_id': 'task-1', 'comment_id': 'cmt-1',
            },
            user_id='user-attacker',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_sec1_mark_another_users_notification_returns_400_or_0(self, aws_env):
        """SEC-1: User cannot mark another user's notification as read."""
        aws_env.seed_user('user-a')
        aws_env.seed_user('user-b')
        aws_env.seed_notification('user-a', 'notif-1', is_read=False)

        # user-b tries to mark user-a's notification
        event = make_event(
            'PATCH', '/notifications',
            body={'notificationIds': ['notif-1']},
            user_id='user-b',
        )
        resp = rest_api.app.resolve(event, {})
        # Returns 200 but updated=0 (notification not found for this user)
        assert resp['statusCode'] == 200
        body = json.loads(resp['body'])
        assert body['updated'] == 0

        # Verify user-a's notification is still unread
        item = aws_env.tbl('TaskManager-Notifications-test').get_item(
            Key={'userId': 'user-a', 'notificationId': 'notif-1'}
        ).get('Item')
        assert item['isRead'] is False


class TestDiscordSSRF:
    """SEC-9: Discord settings must reject non-Discord webhook URLs."""

    def test_non_discord_url_rejected(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-a', 'user-owner')
        # Promote to admin so role check passes
        aws_env.tbl('TaskManager-WorkspaceMembers-test').update_item(
            Key={'workspaceId': 'ws-a', 'userId': 'user-owner'},
            UpdateExpression='SET #r = :r',
            ExpressionAttributeNames={'#r': 'role'},
            ExpressionAttributeValues={':r': 'admin'},
        )

        event = make_event(
            'PUT', '/workspaces/ws-a/settings/discord',
            path_params={'ws_id': 'ws-a'},
            body={'webhookUrl': 'https://evil.com/exfiltrate', 'enabled': True},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400

    def test_valid_discord_url_accepted(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-a', 'user-owner')
        aws_env.tbl('TaskManager-WorkspaceMembers-test').update_item(
            Key={'workspaceId': 'ws-a', 'userId': 'user-owner'},
            UpdateExpression='SET #r = :r',
            ExpressionAttributeNames={'#r': 'role'},
            ExpressionAttributeValues={':r': 'admin'},
        )

        event = make_event(
            'PUT', '/workspaces/ws-a/settings/discord',
            path_params={'ws_id': 'ws-a'},
            body={
                'webhookUrl': 'https://discord.com/api/webhooks/123456789/abcABC-_token',
                'enabled': True,
            },
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200

    def test_discordapp_url_accepted(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-a', 'user-owner')
        aws_env.tbl('TaskManager-WorkspaceMembers-test').update_item(
            Key={'workspaceId': 'ws-a', 'userId': 'user-owner'},
            UpdateExpression='SET #r = :r',
            ExpressionAttributeNames={'#r': 'role'},
            ExpressionAttributeValues={':r': 'admin'},
        )

        event = make_event(
            'PUT', '/workspaces/ws-a/settings/discord',
            path_params={'ws_id': 'ws-a'},
            body={
                'webhookUrl': 'https://discordapp.com/api/webhooks/111/token-abc',
                'enabled': True,
            },
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200

    def test_non_member_cannot_set_discord(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-outsider')
        aws_env.seed_workspace('ws-a', 'user-owner')

        event = make_event(
            'PUT', '/workspaces/ws-a/settings/discord',
            path_params={'ws_id': 'ws-a'},
            body={
                'webhookUrl': 'https://discord.com/api/webhooks/123/token',
                'enabled': True,
            },
            user_id='user-outsider',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_member_cannot_set_discord_only_admin(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-member')
        aws_env.seed_workspace('ws-a', 'user-owner')
        aws_env.seed_member('ws-a', 'user-member', 'member')

        event = make_event(
            'PUT', '/workspaces/ws-a/settings/discord',
            path_params={'ws_id': 'ws-a'},
            body={
                'webhookUrl': 'https://discord.com/api/webhooks/123/token',
                'enabled': True,
            },
            user_id='user-member',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403
