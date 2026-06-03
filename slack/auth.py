"""Slack Bot Token 与 auth.test。"""

from __future__ import annotations

from loguru import logger

from config import settings
from network import get_http_client, request_with_retry

_bot_user_id: str | None = None


def get_bot_token() -> str:
    token = (settings.slack_bot_token or "").strip()
    if not token:
        raise RuntimeError("请配置 SLACK_BOT_TOKEN（xoxb- 开头的 Bot User OAuth Token）")
    return token


def get_bot_user_id() -> str | None:
    """缓存 auth.test 返回的 bot user id，用于识别机器人消息。"""
    global _bot_user_id
    if _bot_user_id:
        return _bot_user_id
    if settings.slack_bot_user_id:
        _bot_user_id = settings.slack_bot_user_id.strip()
        return _bot_user_id

    token = get_bot_token()
    try:
        resp = request_with_retry(
            get_http_client(),
            "POST",
            "https://slack.com/api/auth.test",
            request_name="Slack auth.test",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/x-www-form-urlencoded"},
            timeout=10,
        )
        data = resp.json()
        if data.get("ok"):
            _bot_user_id = data.get("user_id") or data.get("bot_id")
            logger.debug(f"Slack bot user id: {_bot_user_id}")
    except Exception as e:
        logger.debug(f"Slack auth.test 失败: {e}")
    return _bot_user_id
