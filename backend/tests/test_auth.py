"""Auth endpoint tests (signup / login / me / refresh / forgot-password).

Cognito is mocked by moto via the aws_env fixture.
We create a real Cognito User Pool inside moto so the flow works end-to-end.
"""
import json
import time

import boto3
import pytest
from moto import mock_aws

from tests.conftest import make_event, TABLE_SCHEMAS, DDBHelper
from src.handlers import rest_api


# ── Cognito helpers ──────────────────────────────────────────────────────────

def _create_pool_and_client(region='us-east-1'):
    """Create a Cognito User Pool + App Client inside moto and return (pool_id, client_id)."""
    import os
    cog = boto3.client('cognito-idp', region_name=region)
    pool = cog.create_user_pool(
        PoolName='test-pool',
        Policies={'PasswordPolicy': {
            'MinimumLength': 8,
            'RequireUppercase': False,
            'RequireLowercase': False,
            'RequireNumbers': False,
            'RequireSymbols': False,
        }},
    )
    pool_id = pool['UserPool']['Id']
    client = cog.create_user_pool_client(
        UserPoolId=pool_id,
        ClientName='test-client',
        ExplicitAuthFlows=[
            'ALLOW_USER_PASSWORD_AUTH',
            'ALLOW_REFRESH_TOKEN_AUTH',
            'ALLOW_USER_SRP_AUTH',
        ],
        GenerateSecret=False,
    )
    client_id = client['UserPoolClient']['ClientId']
    return pool_id, client_id


@pytest.fixture()
def cognito_env():
    """
    Full moto environment: DynamoDB tables + Cognito User Pool.
    Updates the env vars that common.py already read at import time so the
    handlers point to the newly created resources.
    """
    import os
    with mock_aws():
        # DynamoDB tables
        ddb = boto3.resource('dynamodb', region_name='us-east-1')
        for schema in TABLE_SCHEMAS:
            ddb.create_table(**schema)

        pool_id, client_id = _create_pool_and_client()

        # Patch the module-level constants that handlers/common.py captured at import
        import common as common_mod
        import routes.auth as auth_mod
        common_mod.COGNITO_USER_POOL_ID = pool_id
        common_mod.COGNITO_CLIENT_ID    = client_id
        auth_mod.COGNITO_USER_POOL_ID   = pool_id
        auth_mod.COGNITO_CLIENT_ID      = client_id
        # Re-point the cognito client to the fresh pool
        common_mod.cognito = boto3.client('cognito-idp', region_name='us-east-1')
        auth_mod.cognito   = common_mod.cognito

        os.environ['COGNITO_USER_POOL_ID'] = pool_id
        os.environ['COGNITO_CLIENT_ID']    = client_id

        yield DDBHelper(ddb), pool_id, client_id


# ── Signup tests ──────────────────────────────────────────────────────────────

class TestSignup:
    def test_successful_signup(self, cognito_env):
        _, pool_id, _ = cognito_env
        event = make_event('POST', '/auth/signup', body={
            'email': 'alice@example.com',
            'password': 'Password1',
            'displayName': 'Alice',
        })
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 201
        data = json.loads(resp['body'])
        assert 'userId' in data
        assert data['email'] == 'alice@example.com'
        assert data['displayName'] == 'Alice'

    def test_user_stored_in_dynamo_after_signup(self, cognito_env):
        helper, _, _ = cognito_env
        event = make_event('POST', '/auth/signup', body={
            'email': 'bob@example.com',
            'password': 'Password1',
            'displayName': 'Bob',
        })
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 201
        user_id = json.loads(resp['body'])['userId']
        item = helper.tbl('TaskManager-Users-test').get_item(
            Key={'userId': user_id}
        ).get('Item')
        assert item is not None
        assert item['email'] == 'bob@example.com'

    def test_duplicate_email_returns_409(self, cognito_env):
        event = make_event('POST', '/auth/signup', body={
            'email': 'dup@example.com',
            'password': 'Password1',
            'displayName': 'Dup',
        })
        # First signup
        rest_api.app.resolve(event, {})
        # Duplicate
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 409

    def test_invalid_email_returns_400(self, cognito_env):
        event = make_event('POST', '/auth/signup', body={
            'email': 'not-an-email',
            'password': 'Password1',
            'displayName': 'Test',
        })
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400

    def test_short_password_returns_400(self, cognito_env):
        event = make_event('POST', '/auth/signup', body={
            'email': 'short@example.com',
            'password': 'short',   # < 8 chars
            'displayName': 'Test',
        })
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400

    def test_missing_display_name_returns_400(self, cognito_env):
        event = make_event('POST', '/auth/signup', body={
            'email': 'test@example.com',
            'password': 'Password1',
        })
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400


# ── Login tests ───────────────────────────────────────────────────────────────

class TestLogin:
    def _signup(self, pool_id, email='user@example.com', password='Password1', name='User'):
        """Signup via API then admin-confirm the user so login works without email verification."""
        event = make_event('POST', '/auth/signup', body={
            'email': email, 'password': password, 'displayName': name,
        })
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 201
        # Admin-confirm so the user can log in (moto requires explicit confirmation)
        cog = boto3.client('cognito-idp', region_name='us-east-1')
        cog.admin_confirm_sign_up(UserPoolId=pool_id, Username=email)
        return json.loads(resp['body'])

    def test_successful_login_returns_tokens(self, cognito_env):
        _, pool_id, _ = cognito_env
        self._signup(pool_id, 'login@example.com', 'Password1', 'Login')
        event = make_event('POST', '/auth/login', body={
            'email': 'login@example.com', 'password': 'Password1',
        })
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        assert 'idToken' in data
        assert 'accessToken' in data
        assert 'refreshToken' in data

    def test_wrong_password_returns_401(self, cognito_env):
        _, pool_id, _ = cognito_env
        self._signup(pool_id, 'wrong@example.com', 'Password1', 'Wrong')
        event = make_event('POST', '/auth/login', body={
            'email': 'wrong@example.com', 'password': 'WrongPass',
        })
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 401

    def test_unknown_email_returns_401(self, cognito_env):
        event = make_event('POST', '/auth/login', body={
            'email': 'ghost@example.com', 'password': 'Password1',
        })
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 401

    def test_invalid_email_format_returns_400(self, cognito_env):
        event = make_event('POST', '/auth/login', body={
            'email': 'not-valid', 'password': 'Password1',
        })
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400

    def test_login_returns_user_info(self, cognito_env):
        _, pool_id, _ = cognito_env
        self._signup(pool_id, 'me@example.com', 'Password1', 'Me User')
        event = make_event('POST', '/auth/login', body={
            'email': 'me@example.com', 'password': 'Password1',
        })
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        assert data['user']['email'] == 'me@example.com'
        assert data['user']['displayName'] == 'Me User'


# ── /auth/me tests ────────────────────────────────────────────────────────────

class TestMe:
    def test_returns_profile_for_authenticated_user(self, cognito_env):
        helper, _, _ = cognito_env
        helper.seed_user('user-a', 'a@example.com', 'Alpha')
        event = make_event('GET', '/auth/me', user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        assert data['userId'] == 'user-a'
        assert data['email'] == 'a@example.com'
        assert data['displayName'] == 'Alpha'

    def test_unknown_user_returns_404(self, cognito_env):
        event = make_event('GET', '/auth/me', user_id='ghost')
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 404

    def test_timezone_included_in_response(self, cognito_env):
        helper, _, _ = cognito_env
        helper.seed_user('user-a', 'a@example.com')
        event = make_event('GET', '/auth/me', user_id='user-a')
        resp = rest_api.app.resolve(event, {})
        data = json.loads(resp['body'])
        assert 'timezone' in data


# ── /auth/forgot-password tests ───────────────────────────────────────────────

class TestForgotPassword:
    def test_always_returns_200_for_existing_user(self, cognito_env):
        # Signup first
        event = make_event('POST', '/auth/signup', body={
            'email': 'forgot@example.com', 'password': 'Password1', 'displayName': 'Forgot',
        })
        rest_api.app.resolve(event, {})
        # Forgot
        event = make_event('POST', '/auth/forgot-password', body={
            'email': 'forgot@example.com',
        })
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200

    def test_always_returns_200_for_nonexistent_email(self, cognito_env):
        """User enumeration prevention: same response regardless of email existence."""
        event = make_event('POST', '/auth/forgot-password', body={
            'email': 'ghost@example.com',
        })
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 200
        data = json.loads(resp['body'])
        assert 'message' in data

    def test_invalid_email_returns_400(self, cognito_env):
        event = make_event('POST', '/auth/forgot-password', body={
            'email': 'not-an-email',
        })
        resp = rest_api.app.resolve(event, {})
        assert resp['statusCode'] == 400
