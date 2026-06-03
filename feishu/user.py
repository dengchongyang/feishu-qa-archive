"""飞书用户/机器人名称解析。"""

from loguru import logger

from config import settings
from feishu.token import TokenManager
from network import get_feishu_client, request_with_retry

_user_cache: dict[str, str] = {}
_feishu_client = get_feishu_client()


def get_user_name(open_id: str, allow_remote: bool = True) -> str:
    if open_id in _user_cache:
        return _user_cache[open_id]

    if not allow_remote:
        fallback = f"用户_{open_id[-4:]}"
        _user_cache[open_id] = fallback
        return fallback

    url = f"https://open.feishu.cn/open-apis/contact/v3/users/{open_id}"
    token = TokenManager.get_token()

    try:
        resp = request_with_retry(
            _feishu_client,
            "GET",
            url,
            request_name="获取飞书用户名",
            params={"user_id_type": "open_id"},
            headers={"Authorization": f"Bearer {token}"},
            timeout=5,
        )
        data = resp.json()
        if data.get("code") == 0:
            name = data.get("data", {}).get("user", {}).get("name", "")
            if name:
                _user_cache[open_id] = name
                return name
    except Exception as e:
        logger.debug(f"获取用户名失败: {e}")

    fallback = f"用户_{open_id[-4:]}"
    _user_cache[open_id] = fallback
    return fallback


def get_bot_name(app_id: str) -> str:
    if app_id == settings.feishu_app_id and settings.feishu_bot_name:
        return settings.feishu_bot_name
    return f"机器人_{app_id[-4:]}" if app_id else "机器人"
