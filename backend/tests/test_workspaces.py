"""P1: Workspace CRUD functional tests."""
import json
import pytest
from tests.conftest import make_event
from src.handlers import rest_api


class TestListWorkspaces:
    def test_empty_returns_empty_list(self, aws_env):
        aws_env.seed_user('user-a')
        event = make_event('GET', '/workspaces', user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        assert json.loads(resp['body'])['workspaces'] == []

    def test_lists_own_workspaces(self, aws_env):
        aws_env.seed_user('user-a')
        aws_env.seed_workspace('ws-1', 'user-a', 'Alpha')
        aws_env.seed_workspace('ws-2', 'user-a', 'Beta')
        event = make_event('GET', '/workspaces', user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        ids = [w['workspaceId'] for w in data['workspaces']]
        assert 'ws-1' in ids and 'ws-2' in ids

    def test_does_not_list_other_users_workspaces(self, aws_env):
        aws_env.seed_user('user-a')
        aws_env.seed_user('user-b')
        aws_env.seed_workspace('ws-b', 'user-b', 'B WS')
        event = make_event('GET', '/workspaces', user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        data = json.loads(resp['body'])
        assert all(w['workspaceId'] != 'ws-b' for w in data['workspaces'])


class TestCreateWorkspace:
    def test_create_succeeds(self, aws_env):
        aws_env.seed_user('user-a')
        event = make_event('POST', '/workspaces', body={'name': 'My WS'}, user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 201
        data = json.loads(resp['body'])
        assert data['name'] == 'My WS'
        assert data['role'] == 'owner'
        assert 'workspaceId' in data

    def test_create_missing_name_returns_400(self, aws_env):
        aws_env.seed_user('user-a')
        event = make_event('POST', '/workspaces', body={}, user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400

    def test_create_empty_name_returns_400(self, aws_env):
        aws_env.seed_user('user-a')
        event = make_event('POST', '/workspaces', body={'name': ''}, user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400

    def test_create_name_too_long_returns_400(self, aws_env):
        aws_env.seed_user('user-a')
        event = make_event('POST', '/workspaces', body={'name': 'x' * 101}, user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400

    def test_creator_becomes_owner_in_members_table(self, aws_env):
        aws_env.seed_user('user-a')
        event = make_event('POST', '/workspaces', body={'name': 'New'}, user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        ws_id = json.loads(resp['body'])['workspaceId']
        item = aws_env.tbl('TaskManager-WorkspaceMembers-test').get_item(
            Key={'workspaceId': ws_id, 'userId': 'user-a'}
        ).get('Item')
        assert item is not None
        assert item['role'] == 'owner'


class TestGetWorkspace:
    def test_get_own_workspace(self, aws_env):
        aws_env.seed_user('user-a')
        aws_env.seed_workspace('ws-1', 'user-a', 'Test')
        event = make_event('GET', '/workspaces/ws-1',
                           path_params={'ws_id': 'ws-1'}, user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        assert json.loads(resp['body'])['workspaceId'] == 'ws-1'

    def test_get_foreign_workspace_returns_403(self, aws_env):
        aws_env.seed_user('user-a')
        aws_env.seed_user('user-b')
        aws_env.seed_workspace('ws-b', 'user-b')
        event = make_event('GET', '/workspaces/ws-b',
                           path_params={'ws_id': 'ws-b'}, user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403


class TestUpdateWorkspace:
    def test_owner_can_update(self, aws_env):
        aws_env.seed_user('user-a')
        aws_env.seed_workspace('ws-1', 'user-a', 'Old Name')
        event = make_event('PUT', '/workspaces/ws-1',
                           path_params={'ws_id': 'ws-1'},
                           body={'name': 'New Name'}, user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        # owner is owner (≥admin)

    def test_member_cannot_update(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-member')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-member', 'member')
        event = make_event('PUT', '/workspaces/ws-1',
                           path_params={'ws_id': 'ws-1'},
                           body={'name': 'Hacked'}, user_id='user-member')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_admin_can_update(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-admin')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-admin', 'admin')
        event = make_event('PUT', '/workspaces/ws-1',
                           path_params={'ws_id': 'ws-1'},
                           body={'name': 'Admin Update'}, user_id='user-admin')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200


class TestDeleteWorkspace:
    def test_owner_can_delete(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('DELETE', '/workspaces/ws-1',
                           path_params={'ws_id': 'ws-1'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200

    def test_admin_cannot_delete(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-admin')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-admin', 'admin')
        event = make_event('DELETE', '/workspaces/ws-1',
                           path_params={'ws_id': 'ws-1'}, user_id='user-admin')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_non_member_cannot_delete(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-stranger')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('DELETE', '/workspaces/ws-1',
                           path_params={'ws_id': 'ws-1'}, user_id='user-stranger')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403
