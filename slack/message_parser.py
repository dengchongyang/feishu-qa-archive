"""Slack 消息文本解析。"""

from __future__ import annotations

import re


_SKIP_SUBTYPES = frozenset(
    {
        "channel_join",
        "channel_leave",
        "channel_topic",
        "channel_purpose",
        "channel_name",
        "channel_archive",
        "channel_unarchive",
        "group_join",
        "group_leave",
        "group_topic",
        "group_purpose",
        "group_name",
        "group_archive",
        "group_unarchive",
        "pinned_item",
        "unpinned_item",
        "ekm_access_denied",
        "message_changed",
        "message_deleted",
        "thread_broadcast",
    }
)


def should_skip_message(msg: dict) -> bool:
    if msg.get("type") != "message":
        return True
    subtype = msg.get("subtype") or ""
    if subtype in _SKIP_SUBTYPES:
        return True
    if msg.get("hidden"):
        return True
    return False


def is_bot_message(msg: dict) -> bool:
    if msg.get("bot_id"):
        return True
    if msg.get("subtype") == "bot_message":
        return True
    return False


def _extract_blocks_text(blocks: list) -> str:
    parts: list[str] = []

    def walk(obj):
        if isinstance(obj, dict):
            if obj.get("type") == "mrkdwn" and obj.get("text"):
                parts.append(str(obj["text"]))
            elif obj.get("type") == "plain_text" and obj.get("text"):
                parts.append(str(obj["text"]))
            for key in ("text", "title", "fallback"):
                val = obj.get(key)
                if isinstance(val, str) and val.strip():
                    parts.append(val.strip())
            for v in obj.values():
                if isinstance(v, (dict, list)):
                    walk(v)
        elif isinstance(obj, list):
            for item in obj:
                walk(item)

    walk(blocks)
    return " ".join(p for p in parts if p).strip()


def parse_message_text(msg: dict) -> str:
    text = (msg.get("text") or "").strip()
    blocks = msg.get("blocks")
    if blocks:
        block_text = _extract_blocks_text(blocks)
        if block_text and (not text or len(block_text) > len(text)):
            text = block_text

    attachments = msg.get("attachments") or []
    attach_parts: list[str] = []
    for att in attachments:
        if not isinstance(att, dict):
            continue
        for key in ("text", "fallback", "pretext", "title"):
            val = att.get(key)
            if isinstance(val, str) and val.strip():
                attach_parts.append(val.strip())
    if attach_parts and not text:
        text = " ".join(attach_parts)

    files = msg.get("files") or []
    if files and not text:
        names = [f.get("name", "文件") for f in files if isinstance(f, dict)]
        if names:
            text = "[文件: " + ", ".join(names[:3]) + "]"

    if not text:
        return ""

    # 简化 Slack 链接格式 <http://...|label> -> label
    text = re.sub(r"<([^|>]+)\|([^>]+)>", r"\2", text)
    # 频道/用户 mention 保留可读形式
    text = re.sub(r"<#(C[A-Z0-9]+)\|([^>]+)>", r"#\2", text)
    text = re.sub(r"<@([A-Z0-9]+)>", r"@user", text)
    text = re.sub(r"<(https?://[^>]+)>", r"\1", text)
    return text.strip()
