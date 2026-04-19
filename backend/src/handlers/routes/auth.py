"""Auth routes: signup / login / refresh / me / forgot-password."""
import time
from aws_lambda_powertools.event_handler.api_gateway import Router
from pydantic import BaseModel, EmailStr, Field, ValidationError

from common import (
    ok, err, validation_err, tbl, cognito, get_user_id, new_id, now_ts,
    USERS_TABLE, COGNITO_CLIENT_ID, COGNITO_USER_POOL_ID,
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


class ProfileUpdateReq(BaseModel):
    displayName: str = Field(..., min_length=1, max_length=100)
    timezone: str = Field('Asia/Tokyo', max_length=50)


class ChangePasswordReq(BaseModel):
    accessToken: str
    currentPassword: str
    newPassword: str = Field(..., min_length=8)


@router.post('/auth/signup')
def signup():
    try:
        body = SignupReq(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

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
        return err('このメールアドレスはすでに登録されています', 409)
    except cognito.exceptions.InvalidPasswordException:
        return err('パスワードは8文字以上で入力してください', 400)
    except Exception:
        from common import logger
        logger.exception('signup error')
        return err('サーバーエラーが発生しました。しばらく待ってから再試行してください', 500)

    user_id = resp['UserSub']

    # Auto-confirm and mark email verified: personal app, no email verification flow
    try:
        if not resp['UserConfirmed']:
            cognito.admin_confirm_sign_up(
                UserPoolId=COGNITO_USER_POOL_ID,
                Username=body.email,
            )
        cognito.admin_update_user_attributes(
            UserPoolId=COGNITO_USER_POOL_ID,
            Username=body.email,
            UserAttributes=[{'Name': 'email_verified', 'Value': 'true'}],
        )
    except Exception:
        from common import logger
        logger.exception('post-signup confirm error')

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
        'emailVerificationRequired': False,
    }, status=201)


@router.post('/auth/login')
def login():
    try:
        body = LoginReq(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    try:
        resp = cognito.initiate_auth(
            AuthFlow='USER_PASSWORD_AUTH',
            ClientId=COGNITO_CLIENT_ID,
            AuthParameters={'USERNAME': body.email, 'PASSWORD': body.password},
        )
    except cognito.exceptions.NotAuthorizedException:
        return err('メールアドレスまたはパスワードが正しくありません', 401)
    except cognito.exceptions.UserNotConfirmedException:
        return err('メールアドレスが未確認です。届いた確認メールのリンクをクリックしてください', 403)
    except cognito.exceptions.UserNotFoundException:
        return err('メールアドレスまたはパスワードが正しくありません', 401)
    except Exception:
        from common import logger
        logger.exception('login error')
        return err('サーバーエラーが発生しました。しばらく待ってから再試行してください', 500)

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
        return validation_err(e)

    try:
        resp = cognito.initiate_auth(
            AuthFlow='REFRESH_TOKEN_AUTH',
            ClientId=COGNITO_CLIENT_ID,
            AuthParameters={'REFRESH_TOKEN': body.refreshToken},
        )
    except cognito.exceptions.NotAuthorizedException:
        return err('セッションの有効期限が切れました。再ログインしてください', 401)
    except Exception:
        from common import logger
        logger.exception('refresh error')
        return err('サーバーエラーが発生しました。しばらく待ってから再試行してください', 500)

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
        return validation_err(e)

    try:
        cognito.forgot_password(ClientId=COGNITO_CLIENT_ID, Username=body.email)
    except cognito.exceptions.UserNotFoundException:
        pass  # Don't reveal whether the email exists
    except cognito.exceptions.InvalidParameterException:
        # email_verified=false (auto-confirmed without verification) — fix and retry
        try:
            cognito.admin_update_user_attributes(
                UserPoolId=COGNITO_USER_POOL_ID,
                Username=body.email,
                UserAttributes=[{'Name': 'email_verified', 'Value': 'true'}],
            )
            cognito.forgot_password(ClientId=COGNITO_CLIENT_ID, Username=body.email)
        except Exception:
            pass  # Still return success to prevent user enumeration
    except Exception:
        from common import logger
        logger.exception('forgot-password error')
        return err('サーバーエラーが発生しました。しばらく待ってから再試行してください', 500)

    # Always return success to prevent user enumeration
    return ok({'message': 'If the email exists, a reset code has been sent.'})


@router.put('/auth/me')
def update_me():
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        body = ProfileUpdateReq(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    tbl(USERS_TABLE).update_item(
        Key={'userId': user_id},
        UpdateExpression='SET displayName = :d, #tz = :t, updatedAt = :u',
        ExpressionAttributeNames={'#tz': 'timezone'},
        ExpressionAttributeValues={':d': body.displayName, ':t': body.timezone, ':u': int(time.time())},
    )
    return ok({'displayName': body.displayName, 'timezone': body.timezone})


@router.post('/auth/change-password')
def change_password():
    try:
        get_user_id(router)  # validate session
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        body = ChangePasswordReq(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    try:
        cognito.change_password(
            AccessToken=body.accessToken,
            PreviousPassword=body.currentPassword,
            ProposedPassword=body.newPassword,
        )
    except cognito.exceptions.NotAuthorizedException:
        return err('現在のパスワードが正しくありません', 401)
    except cognito.exceptions.InvalidPasswordException:
        return err('パスワードは8文字以上で入力してください', 400)
    except Exception:
        from common import logger
        logger.exception('change-password error')
        return err('パスワードの変更に失敗しました', 500)

    return ok({'message': 'パスワードを変更しました'})
