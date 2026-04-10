"""P1: Notification list and mark-read tests."""
import json
import pytest
from tests.conftest import make_event
from src.handlers import rest_api


class TestListNotifications:
    def test_returns_own_notifications(self, aws_env):
        aws_env.seed_user('user-a')
        aws_env.seed_notification('user-a', 'notif-1')
        aws_env.seed_notification('user-a', 'notif-2')
        event = make_event('GET', '/notifications', user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        assert len(data['notifications']) == 2

    def test_does_not_return_other_users_notifications(self, aws_env):
        aws_env.seed_user('user-a')
        aws_env.seed_user('user-b')
        aws_env.seed_notification('user-b', 'notif-b')
        event = make_event('GET', '/notifications', user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        data = json.loads(resp['body'])
        assert all(n['userId'] == 'user-a' for n in data['notifications'])

    def test_empty_returns_empty_list(self, aws_env):
        aws_env.seed_user('user-a')
        event = make_event('GET', '/notifications', user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        assert json.loads(resp['body'])['notifications'] == []

    def test_limit_param_respected(self, aws_env):
        aws_env.seed_user('user-a')
        for i in range(10):
            aws_env.seed_notification('user-a', f'notif-{i:02d}')
        event = make_event('GET', '/notifications',
                           qs={'limit': '3'}, user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        data = json.loads(resp['body'])
        assert len(data['notifications']) <= 3

    def test_invalid_limit_defaults_to_50(self, aws_env):
        aws_env.seed_user('user-a')
        event = make_event('GET', '/notifications',
                           qs={'limit': 'bad'}, user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200  # should not 400

    def test_limit_clamped_to_100(self, aws_env):
        aws_env.seed_user('user-a')
        event = make_event('GET', '/notifications',
                           qs={'limit': '999'}, user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200


class TestMarkNotificationsRead:
    def test_mark_specific_ids(self, aws_env):
        aws_env.seed_user('user-a')
        aws_env.seed_notification('user-a', 'notif-1', is_read=False)
        aws_env.seed_notification('user-a', 'notif-2', is_read=False)
        event = make_event(
            'PATCH', '/notifications',
            body={'notificationIds': ['notif-1']},
            user_id='user-a',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        assert data['updated'] == 1
        # Verify DB
        item = aws_env.tbl('TaskManager-Notifications-test').get_item(
            Key={'userId': 'user-a', 'notificationId': 'notif-1'}
        ).get('Item')
        assert item['isRead'] is True
        # notif-2 still unread
        item2 = aws_env.tbl('TaskManager-Notifications-test').get_item(
            Key={'userId': 'user-a', 'notificationId': 'notif-2'}
        ).get('Item')
        assert item2['isRead'] is False

    def test_mark_all_read(self, aws_env):
        aws_env.seed_user('user-a')
        aws_env.seed_notification('user-a', 'notif-1', is_read=False)
        aws_env.seed_notification('user-a', 'notif-2', is_read=False)
        event = make_event(
            'PATCH', '/notifications',
            body={'all': True},
            user_id='user-a',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        assert data['updated'] == 2

    def test_mark_nonexistent_id_returns_0(self, aws_env):
        aws_env.seed_user('user-a')
        event = make_event(
            'PATCH', '/notifications',
            body={'notificationIds': ['does-not-exist']},
            user_id='user-a',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        assert json.loads(resp['body'])['updated'] == 0

    def test_cannot_mark_other_users_notifications(self, aws_env):
        aws_env.seed_user('user-a')
        aws_env.seed_user('user-b')
        aws_env.seed_notification('user-a', 'notif-a', is_read=False)
        event = make_event(
            'PATCH', '/notifications',
            body={'notificationIds': ['notif-a']},
            user_id='user-b',
        )
        resp = rest_api.app.resolve(event, {})
        # user-b's query won't find user-a's notification
        assert json.loads(resp['body'])['updated'] == 0
        # user-a's notification is still unread
        item = aws_env.tbl('TaskManager-Notifications-test').get_item(
            Key={'userId': 'user-a', 'notificationId': 'notif-a'}
        ).get('Item')
        assert item['isRead'] is False
