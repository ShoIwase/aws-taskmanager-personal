"""Categories CRUD functional tests."""
import json
import pytest
from tests.conftest import make_event
from src.handlers import rest_api


class TestListCategories:
    def test_empty_returns_empty_list(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('GET', '/workspaces/ws-1/categories',
                           path_params={'ws_id': 'ws-1'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        assert json.loads(resp['body'])['categories'] == []

    def test_returns_categories_in_workspace(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_category('ws-1', 'cat-1', 'Bug')
        aws_env.seed_category('ws-1', 'cat-2', 'Feature')
        event = make_event('GET', '/workspaces/ws-1/categories',
                           path_params={'ws_id': 'ws-1'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        data = json.loads(resp['body'])
        assert len(data['categories']) == 2

    def test_does_not_return_other_workspace_categories(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_workspace('ws-2', 'user-owner')
        aws_env.seed_category('ws-2', 'cat-x', 'Other')
        event = make_event('GET', '/workspaces/ws-1/categories',
                           path_params={'ws_id': 'ws-1'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        data = json.loads(resp['body'])
        assert all(c['workspaceId'] == 'ws-1' for c in data['categories'])

    def test_non_member_returns_403(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-stranger')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('GET', '/workspaces/ws-1/categories',
                           path_params={'ws_id': 'ws-1'}, user_id='user-stranger')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_viewer_can_list(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-viewer')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-viewer', 'viewer')
        event = make_event('GET', '/workspaces/ws-1/categories',
                           path_params={'ws_id': 'ws-1'}, user_id='user-viewer')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200


class TestCreateCategory:
    def test_member_can_create(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('POST', '/workspaces/ws-1/categories',
                           path_params={'ws_id': 'ws-1'},
                           body={'name': 'Bug', 'color': '#ef4444'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 201
        data = json.loads(resp['body'])
        assert data['name'] == 'Bug'
        assert data['color'] == '#ef4444'
        assert 'categoryId' in data

    def test_missing_name_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('POST', '/workspaces/ws-1/categories',
                           path_params={'ws_id': 'ws-1'},
                           body={'color': '#ef4444'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400

    def test_invalid_color_format_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        for bad_color in ['red', '#gg0000', '#12345', '#1234567', 'ff0000']:
            event = make_event('POST', '/workspaces/ws-1/categories',
                               path_params={'ws_id': 'ws-1'},
                               body={'name': 'Bug', 'color': bad_color},
                               user_id='user-owner')
            resp = rest_api.app.resolve(event, {})
            assert resp['statusCode'] == 400, f'Expected 400 for color={bad_color}'

    def test_valid_color_formats_accepted(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        for color in ['#000000', '#ffffff', '#AABBCC', '#6366f1']:
            event = make_event('POST', '/workspaces/ws-1/categories',
                               path_params={'ws_id': 'ws-1'},
                               body={'name': 'Test', 'color': color},
                               user_id='user-owner')
            resp = rest_api.app.resolve(event, {})
            assert resp['statusCode'] == 201, f'Expected 201 for color={color}'

    def test_viewer_cannot_create(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-viewer')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-viewer', 'viewer')
        event = make_event('POST', '/workspaces/ws-1/categories',
                           path_params={'ws_id': 'ws-1'},
                           body={'name': 'Bug', 'color': '#ef4444'},
                           user_id='user-viewer')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_non_member_cannot_create(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-stranger')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('POST', '/workspaces/ws-1/categories',
                           path_params={'ws_id': 'ws-1'},
                           body={'name': 'Bug', 'color': '#ef4444'},
                           user_id='user-stranger')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_default_color_applied_when_omitted(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('POST', '/workspaces/ws-1/categories',
                           path_params={'ws_id': 'ws-1'},
                           body={'name': 'Bug'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 201
        data = json.loads(resp['body'])
        assert data['color'] == '#6366f1'  # default from CategoryBody


class TestUpdateCategory:
    def test_member_can_update(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_category('ws-1', 'cat-1', 'Old Name')
        event = make_event('PUT', '/workspaces/ws-1/categories/cat-1',
                           path_params={'ws_id': 'ws-1', 'cat_id': 'cat-1'},
                           body={'name': 'New Name', 'color': '#3b82f6'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        assert data['name'] == 'New Name'
        assert data['color'] == '#3b82f6'

    def test_viewer_cannot_update(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-viewer')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-viewer', 'viewer')
        aws_env.seed_category('ws-1', 'cat-1', 'Cat')
        event = make_event('PUT', '/workspaces/ws-1/categories/cat-1',
                           path_params={'ws_id': 'ws-1', 'cat_id': 'cat-1'},
                           body={'name': 'Hacked', 'color': '#ff0000'},
                           user_id='user-viewer')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_invalid_color_on_update_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_category('ws-1', 'cat-1', 'Cat')
        event = make_event('PUT', '/workspaces/ws-1/categories/cat-1',
                           path_params={'ws_id': 'ws-1', 'cat_id': 'cat-1'},
                           body={'name': 'Cat', 'color': 'not-a-color'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400


class TestDeleteCategory:
    def test_member_can_delete(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_category('ws-1', 'cat-1', 'To Delete')
        event = make_event('DELETE', '/workspaces/ws-1/categories/cat-1',
                           path_params={'ws_id': 'ws-1', 'cat_id': 'cat-1'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        # Verify gone from DB
        item = aws_env.tbl('TaskManager-Categories-test').get_item(
            Key={'workspaceId': 'ws-1', 'categoryId': 'cat-1'}
        ).get('Item')
        assert item is None

    def test_viewer_cannot_delete(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-viewer')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-viewer', 'viewer')
        aws_env.seed_category('ws-1', 'cat-1', 'Cat')
        event = make_event('DELETE', '/workspaces/ws-1/categories/cat-1',
                           path_params={'ws_id': 'ws-1', 'cat_id': 'cat-1'},
                           user_id='user-viewer')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_non_member_cannot_delete(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-stranger')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_category('ws-1', 'cat-1', 'Cat')
        event = make_event('DELETE', '/workspaces/ws-1/categories/cat-1',
                           path_params={'ws_id': 'ws-1', 'cat_id': 'cat-1'},
                           user_id='user-stranger')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403
