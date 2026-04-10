"""Dashboard endpoint tests."""
import json
import time
import pytest
from tests.conftest import make_event
from src.handlers import rest_api


class TestDashboard:
    def test_returns_stats_structure(self, aws_env):
        aws_env.seed_user('user-a')
        event = make_event('GET', '/dashboard', user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        assert 'stats' in data
        assert 'myTasks' in data
        stats = data['stats']
        assert 'workspaceCount' in stats
        assert 'unreadNotifications' in stats
        assert 'dueTodayCount' in stats

    def test_workspace_count_reflects_memberships(self, aws_env):
        aws_env.seed_user('user-a')
        aws_env.seed_workspace('ws-1', 'user-a')
        aws_env.seed_workspace('ws-2', 'user-a')
        event = make_event('GET', '/dashboard', user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        data = json.loads(resp['body'])
        assert data['stats']['workspaceCount'] == 2

    def test_workspace_count_zero_for_new_user(self, aws_env):
        aws_env.seed_user('user-new')
        event = make_event('GET', '/dashboard', user_id='user-new')
        resp = rest_api.app.resolve(event, {})
        data = json.loads(resp['body'])
        assert data['stats']['workspaceCount'] == 0

    def test_unread_notifications_count(self, aws_env):
        aws_env.seed_user('user-a')
        aws_env.seed_notification('user-a', 'n-1', is_read=False)
        aws_env.seed_notification('user-a', 'n-2', is_read=False)
        aws_env.seed_notification('user-a', 'n-3', is_read=True)
        event = make_event('GET', '/dashboard', user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        data = json.loads(resp['body'])
        assert data['stats']['unreadNotifications'] == 2

    def test_my_tasks_only_contains_own_assigned_tasks(self, aws_env):
        aws_env.seed_user('user-a')
        aws_env.seed_user('user-b')
        aws_env.seed_workspace('ws-1', 'user-a')
        aws_env.seed_member('ws-1', 'user-b', 'member')
        # Task assigned to user-a
        aws_env.seed_task('ws-1', 'task-a', 'user-a')
        aws_env.tbl('TaskManager-TaskAssignees-test').put_item(Item={
            'taskId': 'task-a', 'userId': 'user-a',
            'workspaceId': 'ws-1', 'assignedAt': 0,
        })
        # Task assigned only to user-b (should NOT appear for user-a)
        aws_env.seed_task('ws-1', 'task-b', 'user-b')
        aws_env.tbl('TaskManager-TaskAssignees-test').put_item(Item={
            'taskId': 'task-b', 'userId': 'user-b',
            'workspaceId': 'ws-1', 'assignedAt': 0,
        })

        event = make_event('GET', '/dashboard', user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        data = json.loads(resp['body'])
        task_ids = [t['taskId'] for t in data['myTasks']]
        assert 'task-a' in task_ids
        assert 'task-b' not in task_ids

    def test_done_tasks_excluded_from_my_tasks(self, aws_env):
        aws_env.seed_user('user-a')
        aws_env.seed_workspace('ws-1', 'user-a')
        aws_env.seed_task('ws-1', 'task-done', 'user-a', status='done')
        aws_env.tbl('TaskManager-TaskAssignees-test').put_item(Item={
            'taskId': 'task-done', 'userId': 'user-a',
            'workspaceId': 'ws-1', 'assignedAt': 0,
        })
        event = make_event('GET', '/dashboard', user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        data = json.loads(resp['body'])
        assert all(t.get('status') != 'done' for t in data['myTasks'])
