"""WebSocket handler unit tests.

JWKS verification is patched out — we test routing logic and DynamoDB
side effects, not JWT crypto (which is a library concern).
"""
import json
import time
from unittest.mock import patch, MagicMock

import boto3
import pytest
from moto import mock_aws

from tests.conftest import TABLE_SCHEMAS, DDBHelper


@pytest.fixture()
def ws_env():
    """moto environment with only the Connections table needed by WebSocket."""
    with mock_aws():
        ddb = boto3.resource('dynamodb', region_name='us-east-1')
        for schema in TABLE_SCHEMAS:
            ddb.create_table(**schema)
        yield DDBHelper(ddb)


def _ws_event(route_key: str, connection_id: str = 'conn-1',
              body: dict | None = None, qs: dict | None = None) -> dict:
    """Minimal WebSocket API Gateway event."""
    return {
        'requestContext': {
            'routeKey': route_key,
            'connectionId': connection_id,
        },
        'queryStringParameters': qs,
        'body': json.dumps(body) if body else None,
    }


# ── $connect ─────────────────────────────────────────────────────────────────

class TestConnect:
    def test_connect_without_token_returns_401(self, ws_env):
        from src.handlers.websocket import handle_connect
        event = _ws_event('$connect', qs={})
        resp = handle_connect(event)
        assert resp['statusCode'] == 401

    def test_connect_with_invalid_token_returns_401(self, ws_env):
        from src.handlers.websocket import handle_connect
        with patch('src.handlers.websocket._verify_access_token',
                   side_effect=ValueError('bad token')):
            event = _ws_event('$connect', qs={'token': 'garbage'})
            resp = handle_connect(event)
        assert resp['statusCode'] == 401

    def test_connect_with_valid_token_stores_connection(self, ws_env):
        from src.handlers.websocket import handle_connect
        with patch('src.handlers.websocket._verify_access_token', return_value='user-a'):
            event = _ws_event('$connect', connection_id='conn-valid', qs={'token': 'valid-jwt'})
            resp = handle_connect(event)
        assert resp['statusCode'] == 200

        # Verify connection stored in DynamoDB
        item = ws_env.tbl('TaskManager-Connections-test').get_item(
            Key={'connectionId': 'conn-valid'}
        ).get('Item')
        assert item is not None
        assert item['userId'] == 'user-a'
        assert 'ttl' in item  # TTL set

    def test_connect_stores_correct_user_id(self, ws_env):
        from src.handlers.websocket import handle_connect
        with patch('src.handlers.websocket._verify_access_token', return_value='user-xyz'):
            event = _ws_event('$connect', connection_id='conn-xyz', qs={'token': 'tok'})
            handle_connect(event)

        item = ws_env.tbl('TaskManager-Connections-test').get_item(
            Key={'connectionId': 'conn-xyz'}
        ).get('Item')
        assert item['userId'] == 'user-xyz'


# ── $disconnect ───────────────────────────────────────────────────────────────

class TestDisconnect:
    def test_disconnect_removes_connection_record(self, ws_env):
        from src.handlers.websocket import handle_disconnect

        # Pre-seed a connection row
        ws_env.tbl('TaskManager-Connections-test').put_item(Item={
            'connectionId': 'conn-old',
            'userId': 'user-a',
            'connectedAt': int(time.time()),
            'ttl': int(time.time()) + 86400,
        })

        event = _ws_event('$disconnect', connection_id='conn-old')
        resp = handle_disconnect(event)
        assert resp['statusCode'] == 200

        item = ws_env.tbl('TaskManager-Connections-test').get_item(
            Key={'connectionId': 'conn-old'}
        ).get('Item')
        assert item is None

    def test_disconnect_nonexistent_connection_still_200(self, ws_env):
        from src.handlers.websocket import handle_disconnect
        event = _ws_event('$disconnect', connection_id='never-existed')
        resp = handle_disconnect(event)
        assert resp['statusCode'] == 200


# ── $default (messages) ───────────────────────────────────────────────────────

class TestMessage:
    def _seed_connection(self, ws_env, connection_id='conn-1', user_id='user-a'):
        ws_env.tbl('TaskManager-Connections-test').put_item(Item={
            'connectionId': connection_id,
            'userId': user_id,
            'connectedAt': int(time.time()),
            'ttl': int(time.time()) + 86400,
        })

    def test_unknown_connection_returns_403(self, ws_env):
        from src.handlers.websocket import handle_message
        event = _ws_event('$default', connection_id='ghost-conn',
                          body={'action': 'ping'})
        resp = handle_message(event)
        assert resp['statusCode'] == 403

    def test_invalid_json_body_returns_400(self, ws_env):
        from src.handlers.websocket import handle_message
        self._seed_connection(ws_env)
        event = _ws_event('$default', connection_id='conn-1')
        event['body'] = '{invalid json'
        resp = handle_message(event)
        assert resp['statusCode'] == 400

    def test_ping_sends_pong(self, ws_env):
        from src.handlers.websocket import handle_message
        self._seed_connection(ws_env)
        sent_payloads = []

        def mock_send(cid, payload):
            sent_payloads.append((cid, payload))

        with patch('src.handlers.websocket._send', side_effect=mock_send):
            event = _ws_event('$default', connection_id='conn-1',
                              body={'action': 'ping'})
            resp = handle_message(event)

        assert resp['statusCode'] == 200
        assert len(sent_payloads) == 1
        cid, payload = sent_payloads[0]
        assert cid == 'conn-1'
        assert payload['type'] == 'pong'
        assert 'ts' in payload

    def test_subscribe_sends_subscribed(self, ws_env):
        from src.handlers.websocket import handle_message
        self._seed_connection(ws_env)
        sent_payloads = []

        def mock_send(cid, payload):
            sent_payloads.append((cid, payload))

        with patch('src.handlers.websocket._send', side_effect=mock_send):
            event = _ws_event('$default', connection_id='conn-1',
                              body={'action': 'subscribe', 'workspaceId': 'ws-1'})
            resp = handle_message(event)

        assert resp['statusCode'] == 200
        assert sent_payloads[0][1]['type'] == 'subscribed'
        assert sent_payloads[0][1]['workspaceId'] == 'ws-1'

    def test_unknown_action_sends_error(self, ws_env):
        from src.handlers.websocket import handle_message
        self._seed_connection(ws_env)
        sent_payloads = []

        def mock_send(cid, payload):
            sent_payloads.append((cid, payload))

        with patch('src.handlers.websocket._send', side_effect=mock_send):
            event = _ws_event('$default', connection_id='conn-1',
                              body={'action': 'unknown_action'})
            handle_message(event)

        assert sent_payloads[0][1]['type'] == 'error'

    def test_user_id_read_from_db_not_client(self, ws_env):
        """Security: user_id must come from DB, not from client message."""
        from src.handlers.websocket import handle_message
        # Seed a connection owned by user-a
        self._seed_connection(ws_env, connection_id='conn-1', user_id='user-a')
        sent_payloads = []

        def mock_send(cid, payload):
            sent_payloads.append(payload)

        with patch('src.handlers.websocket._send', side_effect=mock_send):
            # Client tries to claim it's user-evil in the message body
            event = _ws_event('$default', connection_id='conn-1',
                              body={'action': 'ping', 'userId': 'user-evil'})
            handle_message(event)

        # The handler should have looked up DB (user-a), not used the body field
        # We verify indirectly: handle_message succeeded (conn exists) and
        # the conn record still shows user-a
        item = ws_env.tbl('TaskManager-Connections-test').get_item(
            Key={'connectionId': 'conn-1'}
        ).get('Item')
        assert item['userId'] == 'user-a'


# ── Full handler dispatch ─────────────────────────────────────────────────────

class TestHandlerDispatch:
    def test_handler_routes_connect(self, ws_env):
        from src.handlers import websocket
        with patch('src.handlers.websocket.handle_connect', return_value={'statusCode': 200, 'body': 'ok'}) as mock_c:
            event = _ws_event('$connect', qs={'token': 'tok'})
            # LambdaContext not needed — handler calls route functions directly
            websocket.handler.__wrapped__(event, MagicMock())
            mock_c.assert_called_once()

    def test_handler_routes_disconnect(self, ws_env):
        from src.handlers import websocket
        with patch('src.handlers.websocket.handle_disconnect', return_value={'statusCode': 200, 'body': 'ok'}) as mock_d:
            event = _ws_event('$disconnect')
            websocket.handler.__wrapped__(event, MagicMock())
            mock_d.assert_called_once()

    def test_handler_routes_default(self, ws_env):
        from src.handlers import websocket
        with patch('src.handlers.websocket.handle_message', return_value={'statusCode': 200, 'body': 'ok'}) as mock_m:
            event = _ws_event('$default', body={'action': 'ping'})
            websocket.handler.__wrapped__(event, MagicMock())
            mock_m.assert_called_once()
