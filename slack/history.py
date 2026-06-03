"""Slack 频道历史消息拉取。"""

from __future__ import annotations

import time

from loguru import logger

from config import settings
from slack.api import slack_api
from slack.auth import get_bot_user_id
from slack.message_parser import is_bot_message, parse_message_text, should_skip_message
from slack.user import get_user_display_name


def _parse_message(msg: dict, *, resolve_remote_names: bool) -> dict | None:
    if should_skip_message(msg):
        return None

    text = parse_message_text(msg)
    if not text:
        return None

    ts = msg.get("ts") or ""
    try:
        ts_float = float(ts)
        time_str = time.strftime("%H:%M:%S", time.localtime(ts_float))
        created_at = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(ts_float))
    except (TypeError, ValueError):
        time_str = "unknown"
        created_at = ""

    user_id = msg.get("user") or ""
    bot = is_bot_message(msg)
    bot_uid = get_bot_user_id()
    if bot_uid and user_id == bot_uid:
        bot = True

    if bot:
        sender_name = msg.get("username") or "Bot"
        sender_type = "app"
    else:
        sender_name = get_user_display_name(user_id, allow_remote=resolve_remote_names) if user_id else "未知用户"
        sender_type = "user"

    return {
        "message_id": ts,
        "time": time_str,
        "sender": sender_name,
        "content": text,
        "created_at": created_at,
        "sender_type": sender_type,
        "msg_type": msg.get("subtype") or "message",
    }


def fetch_channel_history_range(
    channel_id: str,
    *,
    start_time_sec: int,
    end_time_sec: int,
    max_messages: int = 10000,
    resolve_remote_names: bool | None = None,
) -> list[dict]:
    """
    分页拉取 Slack 频道在 [start, end] 秒范围内的消息，按时间升序返回。

    需要 Bot Token 具备 channels:history / groups:history 等 scope，
    且 Bot 已加入目标频道。
    """
    if resolve_remote_names is None:
        resolve_remote_names = settings.history_resolve_remote_names

    collected: list[dict] = []
    seen: set[str] = set()
    cursor: str | None = None

    while len(collected) < max_messages:
        limit = min(200, max_messages - len(collected))
        params: dict[str, str | int] = {
            "channel": channel_id,
            "oldest": str(start_time_sec),
            "latest": str(end_time_sec),
            "limit": limit,
        }
        if cursor:
            params["cursor"] = cursor

        data = slack_api("conversations.history", params=params, timeout=60)
        items = data.get("messages") or []

        for item in items:
            msg = _parse_message(item, resolve_remote_names=resolve_remote_names)
            if not msg:
                continue
            mid = msg.get("message_id")
            if mid and mid in seen:
                continue
            if mid:
                seen.add(mid)
            collected.append(msg)

        cursor = (data.get("response_metadata") or {}).get("next_cursor")
        if not cursor or not items:
            break

    collected.sort(key=lambda x: (x.get("created_at") or "", x.get("message_id") or ""))
    if len(collected) > max_messages:
        collected = collected[:max_messages]

    logger.info(f"Slack 历史拉取完成 | channel={channel_id} | count={len(collected)}")
    return collected
