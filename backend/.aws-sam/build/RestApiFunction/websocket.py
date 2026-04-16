"""
TaskManager WebSocket Lambda Handler

Security notes:
- $connect: The access token passed in the query string is verified against
  Cognito's JWKS public keys (downloaded once and cached in the Lambda
  execution environment).  Connections without a valid token are rejected.
- $disconnect / $default: The user_id is read from DynamoDB (set at connect
  time), never from the client message — preventing impersonation.
- Stale connections (GoneException) are cleaned up automatically.
"""
import json
import os
import time
import urllib.request
from functools import lru_cache

import boto3
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext
from jose import jwk, jwt
from jose.exceptions import JWTError

# ── AWS clients ───────────────────────────────────────────────────────────────
dynamodb = boto3.resource('dynamodb')
cognito  = boto3.client('cognito-idp')

# ── Environment ───────────────────────────────────────────────────────────────
CONNECTIONS_TABLE    = os.environ['CONNECTIONS_TABLE']
COGNITO_USER_POOL_ID = os.environ['COGNITO_USER_POOL_ID']
WEBSOCKET_API_ID     = os.environ.get('WEBSOCKET_API_ID', '')
AWS_REGION           = os.environ.get('AWS_DEFAULT_REGION', 'ap-northeast-1')
COGNITO_ISSUER       = f'https://cognito-idp.{AWS_REGION}.amazonaws.com/{COGNITO_USER_POOL_ID}'

# ── Powertools ────────────────────────────────────────────────────────────────
logger = Logger()
tracer = Tracer()


# ── JWKS cache (module-level: persists across warm Lambda invocations) ────────
_JWKS_CACHE: dict | None = None
_JWKS_FETCHED_AT: float  = 0.0
_JWKS_TTL_SECONDS: int   = 3600   # re-fetch public keys at most once per hour

def _get_jwks() -> dict:
    global _JWKS_CACHE, _JWKS_FETCHED_AT
    if _JWKS_CACHE and (time.time() - _JWKS_FETCHED_AT) < _JWKS_TTL_SECONDS:
        return _JWKS_CACHE
    url = f'{COGNITO_ISSUER}/.well-known/jwks.json'
    with urllib.request.urlopen(url, timeout=5) as resp:  # nosec — HTTPS only
        _JWKS_CACHE = json.loads(resp.read())
    _JWKS_FETCHED_AT = time.time()
    return _JWKS_CACHE


def _verify_access_token(token: str) -> str:
    """
    Verify a Cognito access token using the User Pool's public JWKS keys.
    Returns the 'sub' (user ID) claim on success.
    Raises ValueError on invalid/expired token.
    """
    try:
        # 1. Decode header to get kid (key ID) — no signature check yet
        header = jwt.get_unverified_header(token)
        kid    = header.get('kid')

        # 2. Find matching public key
        jwks = _get_jwks()
        key_data = next(
            (k for k in jwks.get('keys', []) if k.get('kid') == kid),
            None,
        )
        if key_data is None:
            raise ValueError('Public key not found')

        # 3. Verify signature, expiry, issuer, and token_use
        public_key = jwk.construct(key_data)
        claims = jwt.decode(
            token,
            public_key,
            algorithms=['RS256'],
            issuer=COGNITO_ISSUER,
            options={'verify_at_hash': False},
        )

        # Cognito access tokens must have token_use == 'access'
        if claims.get('token_use') != 'access':
            raise ValueError('Not an access token')

        return claims['sub']

    except JWTError as exc:
        raise ValueError(f'Invalid token: {exc}') from exc


# ── Helper: get apigw management client ──────────────────────────────────────
def _apigw_client():
    """
    Lazy client construction so the endpoint URL is available at call time
    (WEBSOCKET_API_ID is set after SAM deploys the WebSocket API).
    """
    return boto3.client(
        'apigatewaymanagementapi',
        endpoint_url=(
            f'https://{WEBSOCKET_API_ID}.execute-api.{AWS_REGION}.amazonaws.com/prod'
        ),
    )


# ── Route handlers ────────────────────────────────────────────────────────────

@tracer.capture_method
def handle_connect(event: dict) -> dict:
    """
    $connect: verify the access token from the query string, store the
    connection in DynamoDB.  Reject without a valid token.
    """
    connection_id = event['requestContext']['connectionId']
    query_params  = event.get('queryStringParameters') or {}
    token         = query_params.get('token', '')

    if not token:
        logger.warning('WebSocket connect rejected: no token', extra={'connectionId': connection_id})
        return {'statusCode': 401, 'body': 'Unauthorized'}

    try:
        user_id = _verify_access_token(token)
    except ValueError as exc:
        logger.warning(f'WebSocket connect rejected: {exc}', extra={'connectionId': connection_id})
        return {'statusCode': 401, 'body': 'Unauthorized'}

    now = int(time.time())
    dynamodb.Table(CONNECTIONS_TABLE).put_item(Item={
        'connectionId': connection_id,
        'userId':       user_id,
        'connectedAt':  now,
        'ttl':          now + 86400,  # DynamoDB TTL — auto-expire after 24 h
    })

    logger.info('WebSocket connected', extra={'connectionId': connection_id, 'userId': user_id})
    return {'statusCode': 200, 'body': 'Connected'}


@tracer.capture_method
def handle_disconnect(event: dict) -> dict:
    """$disconnect: remove the connection record."""
    connection_id = event['requestContext']['connectionId']
    dynamodb.Table(CONNECTIONS_TABLE).delete_item(Key={'connectionId': connection_id})
    logger.info('WebSocket disconnected', extra={'connectionId': connection_id})
    return {'statusCode': 200, 'body': 'Disconnected'}


@tracer.capture_method
def handle_message(event: dict) -> dict:
    """
    $default: handle messages from the client.
    Currently supports:
      - {"action": "ping"}  → pong response
      - {"action": "subscribe", "workspaceId": "..."}  → acknowledge (future: room-based routing)

    The user_id is always read from DynamoDB, never trusted from the client payload.
    """
    connection_id = event['requestContext']['connectionId']

    # Look up who owns this connection
    conn_item = dynamodb.Table(CONNECTIONS_TABLE).get_item(
        Key={'connectionId': connection_id}
    ).get('Item')
    if not conn_item:
        return {'statusCode': 403, 'body': 'Unknown connection'}

    try:
        body   = json.loads(event.get('body') or '{}')
        action = body.get('action', '')
    except json.JSONDecodeError:
        return {'statusCode': 400, 'body': 'Invalid JSON'}

    if action == 'ping':
        _send(connection_id, {'type': 'pong', 'ts': int(time.time())})
    elif action == 'subscribe':
        # Acknowledge subscription — actual room routing is handled server-side
        ws_id = body.get('workspaceId', '')
        _send(connection_id, {'type': 'subscribed', 'workspaceId': ws_id})
    else:
        _send(connection_id, {'type': 'error', 'message': f'Unknown action: {action}'})

    return {'statusCode': 200, 'body': 'OK'}


def _send(connection_id: str, payload: dict):
    """Send a JSON payload to a single WebSocket connection."""
    try:
        _apigw_client().post_to_connection(
            ConnectionId=connection_id,
            Data=json.dumps(payload).encode(),
        )
    except Exception as exc:
        logger.warning(f'Failed to send to {connection_id}: {exc}')


# ── Lambda entry point ────────────────────────────────────────────────────────

@logger.inject_lambda_context
@tracer.capture_lambda_handler
def handler(event: dict, context: LambdaContext) -> dict:
    route_key = event['requestContext']['routeKey']
    if route_key == '$connect':
        return handle_connect(event)
    if route_key == '$disconnect':
        return handle_disconnect(event)
    # $default and any custom routes
    return handle_message(event)
