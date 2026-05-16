"""P1: Task CRUD functional tests."""
import json
import pytest
from tests.conftest import make_event
from src.handlers import rest_api


def _create_task(aws_env, ws_id, user_id, **body_kwargs):
    body = {'title': 'Test Task', **body_kwargs}
    event = make_event(
        'POST', f'/workspaces/{ws_id}/tasks',
        path_params={'ws_id': ws_id},
        body=body,
        user_id=user_id,
    )
    resp = rest_api.app.resolve(event, {})
    return resp, json.loads(resp['body'])


class TestListTasks:
    def test_empty_workspace_returns_empty_list(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('GET', '/workspaces/ws-1/tasks',
                           path_params={'ws_id': 'ws-1'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        body = json.loads(resp['body'])
        assert body['tasks'] == []
        assert body['total'] == 0

    def test_non_member_returns_403(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-stranger')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('GET', '/workspaces/ws-1/tasks',
                           path_params={'ws_id': 'ws-1'}, user_id='user-stranger')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_returns_tasks_in_workspace(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner', title='Alpha')
        aws_env.seed_task('ws-1', 'task-2', 'user-owner', title='Beta')
        event = make_event('GET', '/workspaces/ws-1/tasks',
                           path_params={'ws_id': 'ws-1'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        body = json.loads(resp['body'])
        assert body['total'] == 2

    def test_status_filter(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'task-todo', 'user-owner', status='todo')
        aws_env.seed_task('ws-1', 'task-done', 'user-owner', status='done')
        event = make_event('GET', '/workspaces/ws-1/tasks',
                           path_params={'ws_id': 'ws-1'},
                           qs={'status': 'todo'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        body = json.loads(resp['body'])
        assert all(t['status'] == 'todo' for t in body['tasks'])
        assert body['total'] == 1

    def test_keyword_filter(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner', title='Fix login bug')
        aws_env.seed_task('ws-1', 'task-2', 'user-owner', title='Add dashboard')
        event = make_event('GET', '/workspaces/ws-1/tasks',
                           path_params={'ws_id': 'ws-1'},
                           qs={'q': 'login'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        body = json.loads(resp['body'])
        assert body['total'] == 1
        assert body['tasks'][0]['taskId'] == 'task-1'

    def test_pagination(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        for i in range(5):
            aws_env.seed_task('ws-1', f'task-{i}', 'user-owner', title=f'Task {i}')
        event = make_event('GET', '/workspaces/ws-1/tasks',
                           path_params={'ws_id': 'ws-1'},
                           qs={'per_page': '2', 'page': '1'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        body = json.loads(resp['body'])
        assert len(body['tasks']) == 2
        assert body['total'] == 5
        assert body['perPage'] == 2

    def test_subtasks_excluded_from_default_list(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'parent', 'user-owner', title='Parent')
        aws_env.seed_task('ws-1', 'child', 'user-owner', title='Child', parentId='parent')
        event = make_event('GET', '/workspaces/ws-1/tasks',
                           path_params={'ws_id': 'ws-1'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        body = json.loads(resp['body'])
        # Default list should not include subtasks
        assert all(t.get('parentId') is None for t in body['tasks'])


class TestCreateTask:
    def test_create_minimal_task(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        resp, data = _create_task(aws_env, 'ws-1', 'user-owner')
        assert resp['statusCode'] == 201
        assert data['title'] == 'Test Task'
        assert data['status'] == 'todo'
        assert data['priority'] == 'medium'

    def test_create_missing_title_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('POST', '/workspaces/ws-1/tasks',
                           path_params={'ws_id': 'ws-1'},
                           body={}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400

    def test_create_invalid_status_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        resp, _ = _create_task(aws_env, 'ws-1', 'user-owner', status='invalid')
        assert resp['statusCode'] == 400

    def test_create_invalid_priority_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        resp, _ = _create_task(aws_env, 'ws-1', 'user-owner', priority='INVALID')
        assert resp['statusCode'] == 400

    def test_viewer_cannot_create_task(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-viewer')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-viewer', 'viewer')
        resp, _ = _create_task(aws_env, 'ws-1', 'user-viewer')
        assert resp['statusCode'] == 403

    def test_non_member_cannot_create_task(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-stranger')
        aws_env.seed_workspace('ws-1', 'user-owner')
        resp, _ = _create_task(aws_env, 'ws-1', 'user-stranger')
        assert resp['statusCode'] == 403

    def test_create_all_valid_statuses(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        for status in ('todo', 'in_progress', 'in_review', 'done', 'cancelled'):
            resp, _ = _create_task(aws_env, 'ws-1', 'user-owner', status=status)
            assert resp['statusCode'] == 201, f'Expected 201 for status={status}'

    def test_create_all_valid_priorities(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        for priority in ('none', 'low', 'medium', 'high', 'urgent'):
            resp, _ = _create_task(aws_env, 'ws-1', 'user-owner', priority=priority)
            assert resp['statusCode'] == 201, f'Expected 201 for priority={priority}'

    def test_create_task_with_tags(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_tag('ws-1', 'tag-1', 'Bug')
        resp, data = _create_task(aws_env, 'ws-1', 'user-owner', tagIds=['tag-1'])
        assert resp['statusCode'] == 201
        assert any(t['tagId'] == 'tag-1' for t in data.get('tags', []))


class TestGetTask:
    def test_get_task_detail(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner', title='Detail Test')
        event = make_event('GET', '/workspaces/ws-1/tasks/task-1',
                           path_params={'ws_id': 'ws-1', 'task_id': 'task-1'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        assert data['taskId'] == 'task-1'
        assert 'subtasks' in data

    def test_get_nonexistent_task_returns_404(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('GET', '/workspaces/ws-1/tasks/nonexistent',
                           path_params={'ws_id': 'ws-1', 'task_id': 'nonexistent'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 404

    def test_get_task_includes_subtasks(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'parent', 'user-owner', title='Parent')
        aws_env.seed_task('ws-1', 'child', 'user-owner', title='Child', parentId='parent')
        event = make_event('GET', '/workspaces/ws-1/tasks/parent',
                           path_params={'ws_id': 'ws-1', 'task_id': 'parent'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        data = json.loads(resp['body'])
        subtask_ids = [s['taskId'] for s in data.get('subtasks', [])]
        assert 'child' in subtask_ids


class TestUpdateTask:
    def test_update_status(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner')
        event = make_event('PUT', '/workspaces/ws-1/tasks/task-1',
                           path_params={'ws_id': 'ws-1', 'task_id': 'task-1'},
                           body={'status': 'done'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        assert json.loads(resp['body'])['status'] == 'done'

    def test_update_invalid_status_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner')
        event = make_event('PUT', '/workspaces/ws-1/tasks/task-1',
                           path_params={'ws_id': 'ws-1', 'task_id': 'task-1'},
                           body={'status': 'GARBAGE'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400

    def test_viewer_cannot_update(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-viewer')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-viewer', 'viewer')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner')
        event = make_event('PUT', '/workspaces/ws-1/tasks/task-1',
                           path_params={'ws_id': 'ws-1', 'task_id': 'task-1'},
                           body={'status': 'done'}, user_id='user-viewer')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403


class TestDeleteTask:
    def test_creator_can_delete(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner')
        event = make_event('DELETE', '/workspaces/ws-1/tasks/task-1',
                           path_params={'ws_id': 'ws-1', 'task_id': 'task-1'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200

    def test_admin_can_delete_others_task(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-member')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-member', 'member')
        aws_env.seed_task('ws-1', 'task-1', 'user-member')  # member created it
        event = make_event('DELETE', '/workspaces/ws-1/tasks/task-1',
                           path_params={'ws_id': 'ws-1', 'task_id': 'task-1'},
                           user_id='user-owner')  # owner deletes
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200

    def test_member_cannot_delete_others_task(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-a')
        aws_env.seed_user('user-b')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-a', 'member')
        aws_env.seed_member('ws-1', 'user-b', 'member')
        aws_env.seed_task('ws-1', 'task-1', 'user-a')  # user-a created
        event = make_event('DELETE', '/workspaces/ws-1/tasks/task-1',
                           path_params={'ws_id': 'ws-1', 'task_id': 'task-1'},
                           user_id='user-b')  # user-b tries to delete
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_delete_nonexistent_task_returns_404(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('DELETE', '/workspaces/ws-1/tasks/nonexistent',
                           path_params={'ws_id': 'ws-1', 'task_id': 'nonexistent'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 404


class TestReminderAt:
    def test_create_task_with_reminder(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        future_ts = 9999999999
        resp, data = _create_task(aws_env, 'ws-1', 'user-owner', reminderAt=future_ts)
        assert resp['statusCode'] == 201
        assert data['reminderAt'] == future_ts

    def test_update_task_sets_reminder(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner')
        future_ts = 9999999999
        event = make_event('PUT', '/workspaces/ws-1/tasks/task-1',
                           path_params={'ws_id': 'ws-1', 'task_id': 'task-1'},
                           body={'reminderAt': future_ts}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        assert json.loads(resp['body'])['reminderAt'] == future_ts

    def test_update_task_clears_reminder_with_zero(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_task('ws-1', 'task-1', 'user-owner', reminderAt=9999999999)
        event = make_event('PUT', '/workspaces/ws-1/tasks/task-1',
                           path_params={'ws_id': 'ws-1', 'task_id': 'task-1'},
                           body={'reminderAt': 0}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        assert json.loads(resp['body'])['reminderAt'] == 0

    def test_get_task_returns_reminder(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        future_ts = 9999999999
        aws_env.seed_task('ws-1', 'task-1', 'user-owner', reminderAt=future_ts)
        event = make_event('GET', '/workspaces/ws-1/tasks/task-1',
                           path_params={'ws_id': 'ws-1', 'task_id': 'task-1'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        assert json.loads(resp['body'])['reminderAt'] == future_ts

    def test_create_task_without_reminder_has_no_reminder_field(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        resp, data = _create_task(aws_env, 'ws-1', 'user-owner')
        assert resp['statusCode'] == 201
        assert data.get('reminderAt') is None
