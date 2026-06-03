"""飞书会话元数据。"""

from __future__ import annotations

from urllib.parse import quote

from loguru import logger

from feishu.token import TokenManager
from network import get_feishu_client, request_with_retry

_client = get_feishu_client()


def get_chat_name(chat_id: str) -> str:
    cid = quote(chat_id, safe="")
    url = f"https://open.feishu.cn/open-apis/im/v1/chats/{cid}"
    try:
        resp = request_with_retry(
            _client,
            "GET",
            url,
            request_name="获取会话信息",
            headers={"Authorization": f"Bearer {TokenManager.get_token()}"},
            timeout=10,
        )
        data = resp.json()
        if data.get("code") != 0:
            logger.debug(f"获取群名失败 | {data.get('msg')}")
            return chat_id[:20]
        d = data.get("data") or {}
        name = d.get("name") or d.get("chat_id") or chat_id
        return str(name) if name else chat_id[:20]
    except Exception as e:
        logger.debug(f"获取群名异常 | {e}")
        return chat_id[:20]
