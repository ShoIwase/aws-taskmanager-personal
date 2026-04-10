"""Tags CRUD functional tests."""
import json
import pytest
from tests.conftest import make_event
from src.handlers import rest_api


class TestListTags:
    def test_empty_returns_empty_list(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('GET', '/workspaces/ws-1/tags',
                           path_params={'ws_id': 'ws-1'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        assert json.loads(resp['body'])['tags'] == []

    def test_returns_tags_in_workspace(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_tag('ws-1', 'tag-1', 'Bug')
        aws_env.seed_tag('ws-1', 'tag-2', 'Feature')
        event = make_event('GET', '/workspaces/ws-1/tags',
                           path_params={'ws_id': 'ws-1'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        data = json.loads(resp['body'])
        assert len(data['tags']) == 2

    def test_does_not_return_other_workspace_tags(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_workspace('ws-2', 'user-owner')
        aws_env.seed_tag('ws-2', 'tag-x', 'Other')
        event = make_event('GET', '/workspaces/ws-1/tags',
                           path_params={'ws_id': 'ws-1'}, user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        data = json.loads(resp['body'])
        assert all(t['workspaceId'] == 'ws-1' for t in data['tags'])

    def test_non_member_returns_403(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-stranger')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('GET', '/workspaces/ws-1/tags',
                           path_params={'ws_id': 'ws-1'}, user_id='user-stranger')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_viewer_can_list(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-viewer')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-viewer', 'viewer')
        event = make_event('GET', '/workspaces/ws-1/tags',
                           path_params={'ws_id': 'ws-1'}, user_id='user-viewer')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200


class TestCreateTag:
    def test_member_can_create(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('POST', '/workspaces/ws-1/tags',
                           path_params={'ws_id': 'ws-1'},
                           body={'name': 'Bug', 'color': '#ef4444'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 201
        data = json.loads(resp['body'])
        assert data['name'] == 'Bug'
        assert data['color'] == '#ef4444'
        assert 'tagId' in data

    def test_missing_name_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('POST', '/workspaces/ws-1/tags',
                           path_params={'ws_id': 'ws-1'},
                           body={'color': '#ef4444'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400

    def test_invalid_color_format_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        for bad_color in ['red', '#gg0000', '#12345', 'rgb(0,0,0)', '']:
            event = make_event('POST', '/workspaces/ws-1/tags',
                               path_params={'ws_id': 'ws-1'},
                               body={'name': 'Tag', 'color': bad_color},
                               user_id='user-owner')
            resp = rest_api.app.resolve(event, {})
            assert resp['statusCode'] == 400, f'Expected 400 for color={bad_color!r}'

    def test_valid_hex_colors_accepted(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        for color in ['#000000', '#ffffff', '#AABBCC', '#64748b']:
            event = make_event('POST', '/workspaces/ws-1/tags',
                               path_params={'ws_id': 'ws-1'},
                               body={'name': 'Tag', 'color': color},
                               user_id='user-owner')
            resp = rest_api.app.resolve(event, {})
            assert resp['statusCode'] == 201, f'Expected 201 for color={color}'

    def test_viewer_cannot_create(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-viewer')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-viewer', 'viewer')
        event = make_event('POST', '/workspaces/ws-1/tags',
                           path_params={'ws_id': 'ws-1'},
                           body={'name': 'Bug', 'color': '#ef4444'},
                           user_id='user-viewer')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_non_member_cannot_create(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-stranger')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('POST', '/workspaces/ws-1/tags',
                           path_params={'ws_id': 'ws-1'},
                           body={'name': 'Bug', 'color': '#ef4444'},
                           user_id='user-stranger')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_default_color_applied_when_omitted(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        event = make_event('POST', '/workspaces/ws-1/tags',
                           path_params={'ws_id': 'ws-1'},
                           body={'name': 'Tag'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 201
        data = json.loads(resp['body'])
        assert data['color'] == '#64748b'  # default from TagBody


class TestUpdateTag:
    def test_member_can_update(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_tag('ws-1', 'tag-1', 'Old Name')
        event = make_event('PUT', '/workspaces/ws-1/tags/tag-1',
                           path_params={'ws_id': 'ws-1', 'tag_id': 'tag-1'},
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
        aws_env.seed_tag('ws-1', 'tag-1', 'Tag')
        event = make_event('PUT', '/workspaces/ws-1/tags/tag-1',
                           path_params={'ws_id': 'ws-1', 'tag_id': 'tag-1'},
                           body={'name': 'Hacked', 'color': '#ff0000'},
                           user_id='user-viewer')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_invalid_color_on_update_returns_400(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_tag('ws-1', 'tag-1', 'Tag')
        event = make_event('PUT', '/workspaces/ws-1/tags/tag-1',
                           path_params={'ws_id': 'ws-1', 'tag_id': 'tag-1'},
                           body={'name': 'Tag', 'color': 'not-a-color'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400


class TestDeleteTag:
    def test_member_can_delete(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_tag('ws-1', 'tag-1', 'To Delete')
        event = make_event('DELETE', '/workspaces/ws-1/tags/tag-1',
                           path_params={'ws_id': 'ws-1', 'tag_id': 'tag-1'},
                           user_id='user-owner')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        # Verify gone from DB
        item = aws_env.tbl('TaskManager-Tags-test').get_item(
            Key={'workspaceId': 'ws-1', 'tagId': 'tag-1'}
        ).get('Item')
        assert item is None

    def test_viewer_cannot_delete(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-viewer')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_member('ws-1', 'user-viewer', 'viewer')
        aws_env.seed_tag('ws-1', 'tag-1', 'Tag')
        event = make_event('DELETE', '/workspaces/ws-1/tags/tag-1',
                           path_params={'ws_id': 'ws-1', 'tag_id': 'tag-1'},
                           user_id='user-viewer')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403

    def test_non_member_cannot_delete(self, aws_env):
        aws_env.seed_user('user-owner')
        aws_env.seed_user('user-stranger')
        aws_env.seed_workspace('ws-1', 'user-owner')
        aws_env.seed_tag('ws-1', 'tag-1', 'Tag')
        event = make_event('DELETE', '/workspaces/ws-1/tags/tag-1',
                           path_params={'ws_id': 'ws-1', 'tag_id': 'tag-1'},
                           user_id='user-stranger')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 403
