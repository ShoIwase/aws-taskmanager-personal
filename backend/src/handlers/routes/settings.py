"""User / workspace settings — Discord webhook configuration."""
import re
from aws_lambda_powertools.event_handler.api_gateway import Router
from pydantic import BaseModel, Field, field_validator, ValidationError

from common import (
    ok, err, validation_err, tbl, get_user_id, require_membership,
    DISCORD_SETTINGS_TABLE, _send_discord,
)

router = Router()

# Matches Discord webhook URLs strictly
_DISCORD_RE = re.compile(
    r'^https://discord(?:app)?\.com/api/webhooks/\d+/[\w-]+$'
)


class DiscordSettingsBody(BaseModel):
    webhookUrl: str | None = Field(None, max_length=500)
    enabled:    bool = True
    events:     list[str] = Field(default_factory=list)

    @field_validator('webhookUrl')
    @classmethod
    def validate_url(cls, v: str | None) -> str | None:
        if v and not _DISCORD_RE.match(v):
            raise ValueError('Invalid Discord webhook URL')
        return v


@router.get('/workspaces/<ws_id>/settings/discord')
def get_discord_settings(ws_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='admin')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    item = tbl(DISCORD_SETTINGS_TABLE).get_item(
        Key={'workspaceId': ws_id}
    ).get('Item')

    if not item:
        return ok({'workspaceId': ws_id, 'webhookUrl': None, 'enabled': False, 'events': []})
    return ok(item)


@router.put('/workspaces/<ws_id>/settings/discord')
def update_discord_settings(ws_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='admin')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    try:
        body = DiscordSettingsBody(**router.current_event.json_body)
    except ValidationError as e:
        return validation_err(e)

    item = {
        'workspaceId': ws_id,
        'webhookUrl':  body.webhookUrl,
        'enabled':     body.enabled,
        'events':      body.events,
        'updatedBy':   user_id,
    }
    tbl(DISCORD_SETTINGS_TABLE).put_item(Item=item)
    return ok(item)


@router.delete('/workspaces/<ws_id>/settings/discord')
def delete_discord_settings(ws_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='admin')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    tbl(DISCORD_SETTINGS_TABLE).delete_item(Key={'workspaceId': ws_id})
    return ok({'message': 'Discord settings removed'})


@router.post('/workspaces/<ws_id>/settings/discord/test')
def test_discord_settings(ws_id: str):
    try:
        user_id = get_user_id(router)
    except PermissionError:
        return err('Unauthorized', 401)

    try:
        require_membership(ws_id, user_id, min_role='admin')
    except (ValueError, PermissionError) as e:
        return err(str(e), 403)

    ds = tbl(DISCORD_SETTINGS_TABLE).get_item(Key={'workspaceId': ws_id}).get('Item')
    if not ds or not ds.get('webhookUrl'):
        return err('Discord Webhook URLが設定されていません', 400)

    success = _send_discord(
        ds['webhookUrl'],
        'task_assigned',
        '🔔 テスト送信',
        'TaskManagerからのテスト通知です。Discord設定が正常に機能しています。',
    )
    if not success:
        return err('Discordへの送信に失敗しました。Webhook URLが正しいか確認してください。', 502)
    return ok({'message': 'テストメッセージを送信しました'})
