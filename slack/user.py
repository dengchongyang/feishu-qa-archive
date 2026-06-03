"""Slack 用户显示名。"""

from loguru import logger

from slack.api import slack_api

_user_cache: dict[str, str] = {}


def get_user_display_name(user_id: str, *, allow_remote: bool = True) -> str:
    if not user_id:
        return "未知用户"
    if user_id in _user_cache:
        return _user_cache[user_id]

    if not allow_remote:
        fallback = f"用户_{user_id[-4:]}"
        _user_cache[user_id] = fallback
        return fallback

    try:
        data = slack_api("users.info", params={"user": user_id}, timeout=10)
        user = data.get("user") or {}
        profile = user.get("profile") or {}
        name = (
            profile.get("display_name")
            or profile.get("real_name")
            or user.get("name")
            or ""
        )
        if name:
            _user_cache[user_id] = str(name)
            return str(name)
    except Exception as e:
        logger.debug(f"获取 Slack 用户名失败 | user={user_id} | {e}")

    fallback = f"用户_{user_id[-4:]}"
    _user_cache[user_id] = fallback
    return fallback
