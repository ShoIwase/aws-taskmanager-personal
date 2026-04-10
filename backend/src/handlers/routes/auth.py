"""Auth routes: signup / login / refresh / me / forgot-password."""
import time
from aws_lambda_powertools.event_handler.api_gateway import Router
from pydantic import BaseModel, EmailStr, Field, ValidationError

from handlers.common import (
    ok, err, tbl, cognito, get_user_id, new_id, now_ts,
    USERS_TABLE, COGNITO_CLIENT_ID,
)

router = Router()


class SignupReq(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    displayName: str = Field(..., min_length=1, max_length=100)
    timezone: str = 'Asia/Tokyo'


class LoginReq(BaseModel):
    email: EmailStr
    password: str


class RefreshReq(BaseModel):
    refreshToken: str


class ForgotReq(BaseModel):
    email: EmailStr


@router.post('/auth/signup')
def signup():
    try:
        body = SignupReq(**router.current_event.json_body)
    except ValidationError as e:
        return err(str(e))

    try:
        resp = cognito.sign_up(
            ClientId=COGNITO_CLIENT_ID,
            Username=body.email,
            Password=body.password,
            UserAttributes=[
                {'Name': 'email', 'Value': body.email},
                {'Name': 'name',  'Value': body.displayName},
            ],
        )
    except cognito.exceptions.UsernameExistsException:
        return err('Email already exists', 409)
    except cognito.exceptions.InvalidPasswordException as e:
        return err(str(e))
    except Exception:
        from handlers.common import logger
        logger.exception('signup error')
        return err('Internal server error', 500)

    user_id = resp['UserSub']
    tbl(USERS_TABLE).put_item(Item={
        'userId':      user_id,
        'email':       body.email,
        'displayName': body.displayName,
        'timezone':    body.timezone,
        'avatarUrl':   '',
        'createdAt':   now_ts(),
        'updatedAt':   now_ts(),
    })
    return ok({
        'userId':                    user_id,
        'email':                     body.email,
        'displayName':               body.displayName,
        'emailVerificationRequired': not resp['UserConfirmed'],
    }, status=201)


@router.post('/auth/login')
def login():
    try:
        body = LoginReq(**router.current_event.json_body)
    except ValidationError as e:
        return err(str(e))

    try:
        resp = cognito.initiate_auth(
            AuthFlow='USER_PASSWORD_AUTH',
            ClientId=COGNITO_CLIENT_ID,
            AuthParameters={'USERNAME': body.email, 'PASSWORD': body.password},
        )
    except cognito.exceptions.NotAuthorizedException:
        return err('Invalid email or password', 401)
    except cognito.exceptions.UserNotConfirmedException:
        return err('Email not verified', 403)
    except cognito.exceptions.UserNotFoundException:
        return err('Invalid email or password', 401)
    except Exception:
        from handlers.common import logger
        logger.exception('login error')
        return err('Internal server error', 500)

    auth = resp['AuthenticationResult']

    # Use AccessToken to call GetUser — avoids decoding JWT without signature check
    user_info: dict = {}
    try:
        cog_user = cognito.get_user(AccessToken=auth['AccessToken'])
        attrs    = {a['Name']: a['Value'] for a in cog_user.get('UserAttributes', [])}
        user_id  = attrs.get('sub', '')
        if user_id:
            user_info = tbl(USERS_TABLE).get_item(Key={'userId': user_id}).get('Item', {})
    except Exception:
        pass

    return ok({
        'idToken':      auth['IdToken'],
        'accessToken':  auth['AccessToken'],
        'refreshToken': auth['RefreshToken'],
        'expiresIn':    auth['ExpiresIn'],
        'user': {
            'userId':      user_info.get('userId', ''),
            'email':       user_info.get('email', body.email),
            'displayName': user_info.get('displayName', ''),
            'avatarUrl':   user_info.get('avatarUrl', ''),
        },
    })


@router.post('/auth/refresh')
def refresh():
    try:
        body = RefreshReq(**router.current_event.json_body)
    except ValidationError as e:
        return err(str(e))

    try:
        resp = cognito.initiate_auth(
            AuthFlow='REFRESH_TOKEN_AUTH',
            ClientId=COGNITO_CLIENT_ID,
            AuthParameters={'REFRESH_TOKEN': body.refreshToken},
        )
    except cognito.exceptions.NotAuthorizedException:
        return err('Invalid or expired refresh token', 401)
    except Exception:
        from handlers.common import logger
        logger.exception('refresh error')
        return err('Internal server error', 500)

    auth = resp['AuthenticationResult']
    return ok({
        'idToken':     auth['IdToken'],
        'accessToken': auth['AccessToken'],
        'expiresIn':   auth['ExpiresIn'],
    })


@router.get('/auth/me')
def me():
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    item = tbl(USERS_TABLE).get_item(Key={'userId': user_id}).get('Item')
    if not item:
        return err('User not found', 404)
    return ok({
        'userId':      item['userId'],
        'email':       item['email'],
        'displayName': item.get('displayName', ''),
        'avatarUrl':   item.get('avatarUrl', ''),
        'timezone':    item.get('timezone', 'Asia/Tokyo'),
    })


@router.post('/auth/forgot-password')
def forgot_password():
    try:
        body = ForgotReq(**router.current_event.json_body)
    except ValidationError as e:
        return err(str(e))

    try:
        cognito.forgot_password(ClientId=COGNITO_CLIENT_ID, Username=body.email)
    except cognito.exceptions.UserNotFoundException:
        pass  # Don't reveal whether the email exists
    except Exception:
        from handlers.common import logger
        logger.exception('forgot-password error')
        return err('Internal server error', 500)

    # Always return success to prevent user enumeration
    return ok({'message': 'If the email exists, a reset code has been sent.'})
