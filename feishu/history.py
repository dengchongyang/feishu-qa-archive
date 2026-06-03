"""飞书聊天历史拉取（分页、分时间窗）。"""

import time

import httpx
from loguru import logger

from config import settings
from feishu.message_parser import (
    parse_file,
    parse_image,
    parse_interactive,
    parse_post,
    parse_text,
)
from feishu.token import TokenManager
from feishu.user import get_bot_name, get_user_name
from network import get_feishu_client, request_with_retry

_feishu_client = get_feishu_client()


def get_message_by_id(message_id: str, token: str) -> str | None:
    url = f"https://open.feishu.cn/open-apis/im/v1/messages/{message_id}"
    try:
        resp = request_with_retry(
            _feishu_client,
            "GET",
            url,
            request_name="获取引用消息",
            headers={"Authorization": f"Bearer {token}"},
            timeout=5,
        )
        data = resp.json()
        if data.get("code") != 0:
            return None
        item = data.get("data", {}).get("items", [{}])[0]
        msg_type = item.get("msg_type")
        body = item.get("body", {})
        content = body.get("content", "{}")
        mentions = item.get("mentions", [])
        if msg_type == "text":
            return parse_text(content, mentions)
        if msg_type == "post":
            text, _ = parse_post(content)
            return text
        if msg_type == "interactive":
            return parse_interactive(content)
        return f"[{msg_type}]"
    except Exception as e:
        logger.debug(f"获取引用消息失败: {e}")
        return None


def _parse_message(
    item: dict,
    token: str,
    *,
    resolve_remote_names: bool = False,
    resolve_quotes: bool = False,
) -> dict | None:
    try:
        msg_type = item.get("msg_type")
        message_id = item.get("message_id")
        parent_id = item.get("parent_id")
        body = item.get("body", {})
        content = body.get("content", "{}")

        sender = item.get("sender", {})
        sender_type = sender.get("sender_type")
        sender_id = sender.get("id", "")

        create_time = item.get("create_time", "")
        time_str = time.strftime("%H:%M:%S", time.localtime(int(create_time) / 1000)) if create_time else "unknown"
        created_at = (
            time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(int(create_time) / 1000))
            if create_time
            else ""
        )

        if sender_type == "app":
            sender_name = get_bot_name(sender_id)
        else:
            sender_name = get_user_name(sender_id, allow_remote=resolve_remote_names) if sender_id else "未知用户"

        mentions = item.get("mentions", [])
        quoted_text = get_message_by_id(parent_id, token) if parent_id and resolve_quotes else None

        text_content = None
        if msg_type == "text":
            text_content = parse_text(content, mentions)
        elif msg_type == "image":
            text_content, _ = parse_image(content, message_id, token)
        elif msg_type == "interactive":
            text_content = parse_interactive(content)
        elif msg_type == "post":
            text_content, _ = parse_post(content, message_id, token)
        elif msg_type == "file":
            text_content = parse_file(content, message_id, token)
        elif msg_type in ("media", "audio", "sticker", "share_chat", "share_user", "system"):
            labels = {
                "media": "[媒体]",
                "audio": "[语音]",
                "sticker": "[表情]",
                "share_chat": "[分享群]",
                "share_user": "[分享用户]",
                "system": "[系统消息]",
            }
            text_content = labels.get(msg_type, f"[{msg_type}]")
        else:
            logger.debug(f"跳过未知消息类型: {msg_type}")
            return None

        if not text_content:
            return None

        if quoted_text:
            quote_preview = quoted_text[:50] + "..." if len(quoted_text) > 50 else quoted_text
            text_content = f"[回复: {quote_preview}] {text_content}"

        return {
            "message_id": message_id,
            "time": time_str,
            "sender": sender_name,
            "content": text_content,
            "created_at": created_at,
            "sender_type": sender_type or "",
            "msg_type": msg_type or "",
        }
    except Exception as e:
        logger.debug(f"解析消息失败: {e}")
        return None


def _fetch_one_window(
    chat_id: str,
    start_time_sec: int,
    end_time_sec: int,
    max_messages: int,
    token: str,
    *,
    resolve_remote_names: bool,
    resolve_quotes: bool,
) -> list[dict]:
    url = "https://open.feishu.cn/open-apis/im/v1/messages"
    collected: list[dict] = []
    page_token: str | None = None

    while len(collected) < max_messages:
        params: dict[str, str] = {
            "container_id_type": "chat",
            "container_id": chat_id,
            "start_time": str(start_time_sec),
            "end_time": str(end_time_sec),
            "page_size": "50",
            "sort_type": "ByCreateTimeDesc",
        }
        if page_token:
            params["page_token"] = page_token

        try:
            resp = request_with_retry(
                _feishu_client,
                "GET",
                url,
                request_name="分页获取聊天历史",
                params=params,
                headers={"Authorization": f"Bearer {token}"},
                timeout=30,
            )
            data = resp.json()
        except httpx.HTTPError as e:
            logger.error(f"分页获取历史失败 | chat_id={chat_id} | {e}")
            break

        if data.get("code") != 0:
            logger.warning(f"分页获取历史 API 错误 | chat_id={chat_id} | msg={data.get('msg')}")
            break

        items = data.get("data", {}).get("items", [])
        for item in items:
            msg = _parse_message(
                item,
                token,
                resolve_remote_names=resolve_remote_names,
                resolve_quotes=resolve_quotes,
            )
            if msg:
                collected.append(msg)
            if len(collected) >= max_messages:
                break

        if not data.get("data", {}).get("has_more"):
            break
        page_token = data.get("data", {}).get("page_token")
        if not page_token:
            break

    return collected


def fetch_chat_history_range(
    chat_id: str,
    *,
    start_time_sec: int,
    end_time_sec: int,
    max_messages: int = 10000,
    resolve_remote_names: bool | None = None,
    resolve_quotes: bool | None = None,
) -> list[dict]:
    """分页拉取指定时间范围内的会话消息，按创建时间升序返回。"""
    if resolve_remote_names is None:
        resolve_remote_names = settings.history_resolve_remote_names
    if resolve_quotes is None:
        resolve_quotes = settings.history_resolve_quotes

    token = TokenManager.get_token()
    step = 86400
    merged: list[dict] = []
    seen: set[str] = set()
    t0 = int(start_time_sec)
    t1 = int(end_time_sec)
    w = t0

    while w < t1 and len(merged) < max_messages:
        w_end = min(w + step, t1)
        chunk = _fetch_one_window(
            chat_id,
            w,
            w_end,
            max_messages - len(merged),
            token,
            resolve_remote_names=resolve_remote_names,
            resolve_quotes=resolve_quotes,
        )
        for m in chunk:
            mid = m.get("message_id")
            if mid and mid in seen:
                continue
            if mid:
                seen.add(mid)
            merged.append(m)
        w = w_end

    merged.sort(key=lambda x: (x.get("created_at") or "", x.get("message_id") or ""))
    if len(merged) > max_messages:
        merged = merged[:max_messages]

    logger.info(f"历史拉取完成 | chat_id={chat_id} | count={len(merged)}")
    return merged
