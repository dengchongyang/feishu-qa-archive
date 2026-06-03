"""问答对写入 qa_archive.jsonl。"""

from __future__ import annotations

import json
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from config import settings
from qa_archive.extract import extract_agent_reply_text
from qa_archive.paths import conversation_log_dir, ensure_output_dirs


def _now_iso() -> str:
    try:
        tz = ZoneInfo(settings.timezone)
    except ZoneInfoNotFoundError:
        tz = ZoneInfo("UTC")
    return datetime.now(tz).isoformat(timespec="seconds")


def append_qa_record(
    *,
    channel: str,
    user_query: str,
    bot_response: str,
    message_id: str = "",
    agent_id: str = "",
    feedback: str = "",
    source: str = "",
    extra: dict | None = None,
) -> None:
    """直接写入一条问答记录。"""
    if not settings.qa_archive_enabled:
        return

    ensure_output_dirs()
    record = {
        "timestamp": _now_iso(),
        "source": source,
        "channel": channel,
        "user_query": (user_query or "").strip(),
        "bot_response": (bot_response or "").strip(),
        "feedback": feedback,
        "agent_id": agent_id,
        "message_id": message_id,
    }
    if extra:
        record.update(extra)

    path = conversation_log_dir() / "qa_archive.jsonl"
    line = json.dumps(record, ensure_ascii=False) + "\n"
    with path.open("a", encoding="utf-8") as f:
        f.write(line)


def append_qa_from_agent_status(
    *,
    channel: str,
    user_query: str,
    agent_id: str,
    message_id: str,
    status_data: dict | None,
    terminal_label: str = "",
    result_summary: str = "",
    cursor_url: str = "",
) -> None:
    """从 Agent 终态 JSON 与摘要字段组装 bot_response 后写入。"""
    extracted = extract_agent_reply_text(status_data)
    parts: list[str] = []
    if extracted:
        parts.append(extracted)
    if result_summary and result_summary not in (extracted or ""):
        parts.append(f"[状态] {terminal_label}: {result_summary}".strip(": "))
    if cursor_url:
        parts.append(f"[Cursor] {cursor_url}")
    bot_response = "\n".join(p for p in parts if p).strip() or result_summary
    append_qa_record(
        channel=channel,
        user_query=user_query,
        bot_response=bot_response,
        message_id=message_id,
        agent_id=agent_id,
    )
