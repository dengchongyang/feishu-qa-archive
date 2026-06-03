"""Slack 频道/会话元数据。"""

from loguru import logger

from slack.api import slack_api


def get_channel_name(channel_id: str) -> str:
    try:
        data = slack_api("conversations.info", params={"channel": channel_id}, timeout=10)
        ch = data.get("channel") or {}
        name = ch.get("name") or ch.get("name_normalized")
        if name:
            prefix = "#" if ch.get("is_channel") or ch.get("is_group") else ""
            return f"{prefix}{name}"
        return channel_id[:20]
    except Exception as e:
        logger.debug(f"获取 Slack 频道名失败 | channel={channel_id} | {e}")
        return channel_id[:20]
