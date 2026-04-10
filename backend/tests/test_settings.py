"""P1: Discord settings (workspace settings) functional tests."""
import json
import pytest
from tests.conftest import make_event
from src.handlers import rest_api

VALID_WEBHOOK = 'https://discord.com/api/webhooks/123456789/abcABC-_token'


def _set_admin(aws_env, ws_id, user_id):
    aws_env.tbl('TaskManager-WorkspaceMembers-test').update_item(
        Key={'workspaceId': ws_id, 'userId': user_id},
        UpdateExpression='SET #r = :r',
        ExpressionAttributeNames={'#r': 'role'},
        ExpressionAttributeValues={':r': 'admin'},
    )


class TestGetDiscordSettings:
    def test_returns_default_when_not_configured(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        _set_admin(aws_env, 'ws-1', 'user-owner')
        event = make_event('GET', '/workspaces/ws-1/settings/discord',
                           path_params={'ws_id': 'ws-1'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        assert data['webhookUrl'] is None
        assert data['enabled'] is False

    def test_member_cannot_get_discord_settings(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-member')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-member', 'member')
        event = make_event('GET', '/workspaces/ws-1/settings/discord',
                           path_params={'ws_id': 'ws-1'}, user_id='user-member')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_non_member_cannot_get_discord_settings(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-stranger')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('GET', '/workspaces/ws-1/settings/discord',
                           path_params={'ws_id': 'ws-1'}, user_id='user-stranger')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403


class TestUpdateDiscordSettings:
    def test_admin_can_set_webhook(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        _set_admin(aws_env, 'ws-1', 'user-owner')
        event = make_event('PUT', '/workspaces/ws-1/settings/discord',
                           path_params={'ws_id': 'ws-1'},
                           body={'webhookUrl': VALID_WEBHOOK, 'enabled': True},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        assert data['webhookUrl'] == VALID_WEBHOOK
        assert data['enabled'] is True

    def test_invalid_webhook_url_rejected(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        _set_admin(aws_env, 'ws-1', 'user-owner')
        for bad_url in [
            'https://evil.com/steal',
            'http://discord.com/api/webhooks/123/token',  # http not https
            'https://discord.com/api/webhooks/abc/token',  # non-numeric id
        ]:
            event = make_event('PUT', '/workspaces/ws-1/settings/discord',
                               path_params={'ws_id': 'ws-1'},
                               body={'webhookUrl': bad_url},
                               user_id='user-owner')
            resp = rest_api.app.resolve(event, {})
            assert resp['statusCode'] == 400, f'Expected 400 for URL: {bad_url}'

    def test_can_set_events_filter(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        _set_admin(aws_env, 'ws-1', 'user-owner')
        event = make_event('PUT', '/workspaces/ws-1/settings/discord',
                           path_params={'ws_id': 'ws-1'},
                           body={
                               'webhookUrl': VALID_WEBHOOK,
                               'enabled': True,
                               'events': ['task_assigned', 'comment_added'],
                           },
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        assert 'task_assigned' in data['events']

    def test_can_disable_without_url(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        _set_admin(aws_env, 'ws-1', 'user-owner')
        event = make_event('PUT', '/workspaces/ws-1/settings/discord',
                           path_params={'ws_id': 'ws-1'},
                           body={'enabled': False},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200


class TestDeleteDiscordSettings:
    def test_admin_can_delete(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        _set_admin(aws_env, 'ws-1', 'user-owner')
        # First set
        set_event = make_event('PUT', '/workspaces/ws-1/settings/discord',
                               path_params={'ws_id': 'ws-1'},
                               body={'webhookUrl': VALID_WEBHOOK, 'enabled': True},
                               user_id='user-owner')
        rest_api.app.resolve(set_event, {})
        # Then delete
        del_event = make_event('DELETE', '/workspaces/ws-1/settings/discord',
                               path_params={'ws_id': 'ws-1'}, user_id='user-owner')
        resp = rest_api.app.resolve(del_event, {})
        assert resp['statusCode'] == 200

    def test_member_cannot_delete(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-member')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-member', 'member')
        event = make_event('DELETE', '/workspaces/ws-1/settings/discord',
                           path_params={'ws_id': 'ws-1'}, user_id='user-member')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403
