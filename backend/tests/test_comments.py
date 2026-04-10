"""P1: Comment CRUD functional tests."""
import json
import pytest
from tests.conftest import make_event
from src.handlers import rest_api


def _create_comment(aws_env, ws_id, task_id, user_id, content='Hello'):
    event = make_event(
        'POST', f'/workspaces/{ws_id}/tasks/{task_id}/comments',
        path_params={'ws_id': ws_id, 'task_id': task_id},
        body={'content': content},
        user_id=user_id,
    )
    resp = rest_api.app.resolve(event, {})
    return resp, json.loads(resp['body'])


class TestListComments:
    def test_empty_task_returns_empty_list(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner')
        event = make_event(
            'GET', '/workspaces/ws-1/tasks/task-1/comments',
            path_params={'ws_id': 'ws-1', 'task_id': 'task-1'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        assert json.loads(resp['body'])['comments'] == []

    def test_non_member_cannot_list_comments(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-stranger')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner')
        event = make_event(
            'GET', '/workspaces/ws-1/tasks/task-1/comments',
            path_params={'ws_id': 'ws-1', 'task_id': 'task-1'},
            user_id='user-stranger',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_list_comments_on_nonexistent_task_returns_404(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event(
            'GET', '/workspaces/ws-1/tasks/nonexistent/comments',
            path_params={'ws_id': 'ws-1', 'task_id': 'nonexistent'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 404


class TestCreateComment:
    def test_member_can_create_comment(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner')
        resp, data = _create_comment(aws_env, 'ws-1', 'task-1', 'user-owner', 'Nice work!')
        assert resp['statusCode'] == 201
        assert data['content'] == 'Nice work!'
        assert data['createdBy'] == 'user-owner'

    def test_viewer_cannot_create_comment(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-viewer')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-viewer', 'viewer')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner')
        resp, _ = _create_comment(aws_env, 'ws-1', 'task-1', 'user-viewer')
        assert resp['statusCode'] == 403

    def test_empty_content_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner')
        event = make_event(
            'POST', '/workspaces/ws-1/tasks/task-1/comments',
            path_params={'ws_id': 'ws-1', 'task_id': 'task-1'},
            body={'content': ''},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400

    def test_comment_on_nonexistent_task_returns_404(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        resp, _ = _create_comment(aws_env, 'ws-1', 'nonexistent', 'user-owner')
        assert resp['statusCode'] == 404


class TestUpdateComment:
    def test_author_can_edit_own_comment(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner')
        _, comment = _create_comment(aws_env, 'ws-1', 'task-1', 'user-owner', 'Original')
        comment_id = comment['commentId']

        event = make_event(
            'PATCH', f'/workspaces/ws-1/tasks/task-1/comments/{comment_id}',
            path_params={
                'ws_id': 'ws-1', 'task_id': 'task-1', 'comment_id': comment_id,
            },
            body={'content': 'Edited'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        assert json.loads(resp['body'])['content'] == 'Edited'

    def test_non_author_cannot_edit_comment(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-member')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-member', 'member')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner')
        _, comment = _create_comment(aws_env, 'ws-1', 'task-1', 'user-owner', 'Original')
        comment_id = comment['commentId']

        event = make_event(
            'PATCH', f'/workspaces/ws-1/tasks/task-1/comments/{comment_id}',
            path_params={
                'ws_id': 'ws-1', 'task_id': 'task-1', 'comment_id': comment_id,
            },
            body={'content': 'Hijacked'},
            user_id='user-member',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403


class TestDeleteComment:
    def test_author_can_delete_own_comment(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner')
        _, comment = _create_comment(aws_env, 'ws-1', 'task-1', 'user-owner')
        comment_id = comment['commentId']
        event = make_event(
            'DELETE', f'/workspaces/ws-1/tasks/task-1/comments/{comment_id}',
            path_params={
                'ws_id': 'ws-1', 'task_id': 'task-1', 'comment_id': comment_id,
            },
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200

    def test_admin_can_delete_others_comment(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-member')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-member', 'member')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner')
        _, comment = _create_comment(aws_env, 'ws-1', 'task-1', 'user-member', 'Member comment')
        comment_id = comment['commentId']

        # owner (acts as admin) deletes member's comment
        event = make_event(
            'DELETE', f'/workspaces/ws-1/tasks/task-1/comments/{comment_id}',
            path_params={
                'ws_id': 'ws-1', 'task_id': 'task-1', 'comment_id': comment_id,
            },
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200

    def test_member_cannot_delete_others_comment(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-a')
        aws_env.seed_user('user-b')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-a', 'member')
        aws_env.seed_member('ws-1', 'user-b', 'member')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner')
        _, comment = _create_comment(aws_env, 'ws-1', 'task-1', 'user-a')
        comment_id = comment['commentId']

        event = make_event(
            'DELETE', f'/workspaces/ws-1/tasks/task-1/comments/{comment_id}',
            path_params={
                'ws_id': 'ws-1', 'task_id': 'task-1', 'comment_id': comment_id,
            },
            user_id='user-b',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403
