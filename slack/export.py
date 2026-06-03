"""Slack 频道 FAQ 导出与回溯。"""

from __future__ import annotations

import json
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from loguru import logger

from config import settings
from qa_archive.backfill import write_faq_markdown
from qa_archive.pairing import extract_faq_pairs
from qa_archive.paths import conversation_log_dir, ensure_output_dirs
from slack.channel_info import get_channel_name
from slack.history import fetch_channel_history_range

NotifyFn = Callable[[str, str], None]
_state_path = conversation_log_dir() / ".backfill_state_slack.json"


def _load_state() -> dict:
    if not _state_path.is_file():
        return {}
    try:
        return json.loads(_state_path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_state(state: dict) -> None:
    ensure_output_dirs()
    _state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _monitored_channel(channel_id: str) -> bool:
    raw = (settings.slack_monitored_channel_ids or "").strip()
    if not raw:
        return True
    allowed = {x.strip() for x in raw.split(",") if x.strip()}
    return channel_id in allowed


def export_faq_markdown_for_channel(
    channel_id: str,
    *,
    days: int | None = None,
    max_messages: int | None = None,
) -> Path:
    days = days if days is not None else settings.group_history_days
    max_messages = max_messages if max_messages is not None else settings.group_history_max_messages

    end_sec = int(time.time())
    start_sec = end_sec - days * 86400
    msgs = fetch_channel_history_range(
        channel_id,
        start_time_sec=start_sec,
        end_time_sec=end_sec,
        max_messages=max_messages,
    )
    channel_name = get_channel_name(channel_id)
    pairs = extract_faq_pairs(msgs)
    return write_faq_markdown(channel_name, pairs, platform="Slack")


def run_slack_channel_backfill(
    channel_id: str,
    *,
    notify: NotifyFn | None = None,
    force: bool = False,
) -> None:
    """Bot 加入频道后异步拉取历史并生成 FAQ 草稿。"""
    if not _monitored_channel(channel_id):
        logger.info(f"Slack 频道不在监听列表，跳过 | channel={channel_id}")
        return

    state = _load_state()
    if not force and state.get(channel_id):
        logger.info(f"Slack 频道已做过历史回溯，跳过 | channel={channel_id}")
        return

    def _notify(text: str) -> None:
        if notify:
            notify(channel_id, text)

    def _job() -> None:
        try:
            _notify("正在读取 Slack 频道记录以建立 FAQ 草稿...")
            out = export_faq_markdown_for_channel(channel_id)
            state[channel_id] = {"done_at": datetime.now().isoformat(timespec="seconds")}
            _save_state(state)
            pairs_count = out.read_text(encoding="utf-8").count("## 配对")
            _notify(f"历史梳理完毕，共识别 {pairs_count} 组潜在问答对。\n文件：{out.name}")
            logger.info(f"Slack 频道 FAQ 已生成 | channel={channel_id} | path={out}")
        except Exception as e:
            logger.exception(f"Slack 频道回溯失败 | channel={channel_id} | {e}")
            _notify(f"历史记录梳理失败：{str(e)[:120]}")

    threading.Thread(target=_job, name=f"slack-backfill-{channel_id[:8]}", daemon=True).start()
