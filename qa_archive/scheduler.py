"""延迟归档调度。"""

from __future__ import annotations

import threading
from typing import Any

from loguru import logger

from config import settings
from qa_archive.archive import append_qa_from_agent_status


def schedule_qa_archive(
    *,
    channel: str,
    user_query: str,
    message_id: str,
    agent_id: str,
    status_data: dict[str, Any] | None,
    terminal_label: str = "",
    result_summary: str = "",
    cursor_url: str = "",
) -> None:
    if not settings.qa_archive_enabled:
        return

    delay = max(0.5, float(settings.qa_archive_delay_seconds))

    def _run() -> None:
        try:
            append_qa_from_agent_status(
                channel=channel,
                user_query=user_query,
                message_id=message_id,
                agent_id=agent_id,
                status_data=status_data,
                terminal_label=terminal_label,
                result_summary=result_summary,
                cursor_url=cursor_url,
            )
        except Exception as e:
            logger.warning(f"问答归档失败 | msg_id={message_id} | {e}")

    threading.Timer(delay, _run).start()
