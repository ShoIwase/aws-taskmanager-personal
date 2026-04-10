"""P1: Workspace member management functional tests."""
import json
import pytest
from tests.conftest import make_event
from src.handlers import rest_api


class TestListMembers:
    def test_member_can_list(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-member')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-member', 'member')
        event = make_event('GET', '/workspaces/ws-1/members',
                           path_params={'ws_id': 'ws-1'}, user_id='user-member')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        assert len(data['members']) == 2  # owner + member

    def test_non_member_cannot_list(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-stranger')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('GET', '/workspaces/ws-1/members',
                           path_params={'ws_id': 'ws-1'}, user_id='user-stranger')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403


class TestUpdateMemberRole:
    def test_admin_can_demote_member(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-member')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-member', 'member')
        event = make_event(
            'PUT', '/workspaces/ws-1/members/user-member',
            path_params={'ws_id': 'ws-1', 'member_id': 'user-member'},
            body={'role': 'viewer'},
            user_id='user-owner',  # owner is ≥ admin
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        assert data['role'] == 'viewer'

    def test_cannot_change_owner_role(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-admin')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-admin', 'admin')
        event = make_event(
            'PUT', '/workspaces/ws-1/members/user-owner',
            path_params={'ws_id': 'ws-1', 'member_id': 'user-owner'},
            body={'role': 'member'},
            user_id='user-admin',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_admin_cannot_demote_another_admin(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-admin-a')
        aws_env.seed_user('user-admin-b')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-admin-a', 'admin')
        aws_env.seed_member('ws-1', 'user-admin-b', 'admin')
        event = make_event(
            'PUT', '/workspaces/ws-1/members/user-admin-b',
            path_params={'ws_id': 'ws-1', 'member_id': 'user-admin-b'},
            body={'role': 'member'},
            user_id='user-admin-a',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_owner_can_demote_admin(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-admin')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-admin', 'admin')
        event = make_event(
            'PUT', '/workspaces/ws-1/members/user-admin',
            path_params={'ws_id': 'ws-1', 'member_id': 'user-admin'},
            body={'role': 'member'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200

    def test_invalid_role_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-member')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-member', 'member')
        event = make_event(
            'PUT', '/workspaces/ws-1/members/user-member',
            path_params={'ws_id': 'ws-1', 'member_id': 'user-member'},
            body={'role': 'superuser'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400

    def test_nonexistent_member_returns_404(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event(
            'PUT', '/workspaces/ws-1/members/ghost-user',
            path_params={'ws_id': 'ws-1', 'member_id': 'ghost-user'},
            body={'role': 'member'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 404


class TestRemoveMember:
    def test_member_can_remove_self(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-member')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-member', 'member')
        event = make_event(
            'DELETE', '/workspaces/ws-1/members/user-member',
            path_params={'ws_id': 'ws-1', 'member_id': 'user-member'},
            user_id='user-member',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200

    def test_admin_can_remove_member(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-member')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-member', 'member')
        event = make_event(
            'DELETE', '/workspaces/ws-1/members/user-member',
            path_params={'ws_id': 'ws-1', 'member_id': 'user-member'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200

    def test_member_cannot_remove_another_member(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-a')
        aws_env.seed_user('user-b')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-a', 'member')
        aws_env.seed_member('ws-1', 'user-b', 'member')
        event = make_event(
            'DELETE', '/workspaces/ws-1/members/user-b',
            path_params={'ws_id': 'ws-1', 'member_id': 'user-b'},
            user_id='user-a',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_cannot_remove_owner_via_delete(self, aws_env):
        """Owner cannot be removed by anyone except themselves (and even then it's restricted)."""
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-admin')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-admin', 'admin')
        event = make_event(
            'DELETE', '/workspaces/ws-1/members/user-owner',
            path_params={'ws_id': 'ws-1', 'member_id': 'user-owner'},
            user_id='user-admin',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_nonexistent_member_returns_404(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event(
            'DELETE', '/workspaces/ws-1/members/ghost',
            path_params={'ws_id': 'ws-1', 'member_id': 'ghost'},
            user_id='user-owner',
        )
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 404
