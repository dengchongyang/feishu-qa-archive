"""群历史 FAQ 提取与入群自动回溯。"""

from __future__ import annotations

import json
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from loguru import logger

from config import settings
from feishu.chat_info import get_chat_name
from feishu.history import fetch_chat_history_range
from qa_archive.pairing import extract_faq_pairs, sanitize_file_component
from qa_archive.paths import conversation_log_dir, ensure_output_dirs

NotifyFn = Callable[[str, str], None]
_state_path = conversation_log_dir() / ".backfill_state.json"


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


def _monitored_chat(chat_id: str) -> bool:
    raw = (settings.monitored_chat_ids or "").strip()
    if not raw:
        return True
    allowed = {x.strip() for x in raw.split(",") if x.strip()}
    return chat_id in allowed


def write_faq_markdown(
    chat_name: str,
    pairs: list[tuple[dict, dict]],
    *,
    platform: str = "",
) -> Path:
    ensure_output_dirs()
    safe = sanitize_file_component(chat_name)
    prefix = f"{platform}_" if platform else ""
    path = conversation_log_dir() / f"{prefix}{safe}_FAQ_History.md"
    platform_note = f"（{platform}）" if platform else ""
    lines = [
        f"# {chat_name} — 历史问答草稿{platform_note}",
        "",
        f"> 自动生成，共 {len(pairs)} 组启发式配对，需人工筛选后入库。",
        "",
    ]
    for idx, (q, a) in enumerate(pairs, start=1):
        lines.append(f"## 配对 {idx}")
        lines.append("")
        lines.append(f"- **问**（{q.get('sender')} @ {q.get('time')}）：{q.get('content', '')}")
        lines.append(f"- **答**（{a.get('sender')} @ {a.get('time')}）：{a.get('content', '')}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def export_faq_markdown_for_chat(
    chat_id: str,
    *,
    days: int | None = None,
    max_messages: int | None = None,
) -> Path:
    days = days if days is not None else settings.group_history_days
    max_messages = max_messages if max_messages is not None else settings.group_history_max_messages

    end_sec = int(time.time())
    start_sec = end_sec - days * 86400
    msgs = fetch_chat_history_range(
        chat_id,
        start_time_sec=start_sec,
        end_time_sec=end_sec,
        max_messages=max_messages,
    )
    chat_name = get_chat_name(chat_id)
    pairs = extract_faq_pairs(msgs)
    return write_faq_markdown(chat_name, pairs)


def normalize_lark_cli_messages(raw: list[dict]) -> list[dict]:
    """将 lark-cli ``im +chat-messages-list`` 输出转为统一消息 dict。"""
    out: list[dict] = []

    def _parse_t(s: str) -> float:
        s = (s or "").strip()
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(s, fmt).timestamp()
            except Exception:
                continue
        return 0.0

    for m in raw:
        sender = m.get("sender") or {}
        st = (sender.get("sender_type") or "user").lower()
        if st == "app":
            continue
        if (m.get("msg_type") or "") == "system":
            continue
        if m.get("deleted") is True:
            continue
        out.append(
            {
                "sender": sender.get("name") or sender.get("id") or "",
                "time": m.get("create_time", ""),
                "content": m.get("content", ""),
                "sender_type": "app" if st == "app" else "user",
                "msg_type": m.get("msg_type", ""),
            }
        )
    out.sort(key=lambda x: _parse_t(x.get("time", "")))
    return out


def export_faq_markdown_from_lark_cli_messages(raw_messages: list[dict], chat_name: str) -> Path:
    normalized = normalize_lark_cli_messages(raw_messages)
    pairs = extract_faq_pairs(normalized)
    return write_faq_markdown(chat_name, pairs)


def run_group_history_backfill(
    chat_id: str,
    *,
    notify: NotifyFn | None = None,
    force: bool = False,
) -> None:
    """机器人入群后异步拉取历史并生成 FAQ 草稿。"""
    if not _monitored_chat(chat_id):
        logger.info(f"群不在监听列表，跳过 | chat_id={chat_id}")
        return

    state = _load_state()
    if not force and state.get(chat_id):
        logger.info(f"该群已做过历史回溯，跳过 | chat_id={chat_id}")
        return

    def _notify(text: str) -> None:
        if notify:
            notify(chat_id, text)

    def _job() -> None:
        try:
            _notify("正在读取群聊记录以建立 FAQ 草稿...")
            out = export_faq_markdown_for_chat(chat_id)
            state[chat_id] = {"done_at": datetime.now().isoformat(timespec="seconds")}
            _save_state(state)
            pairs_count = out.read_text(encoding="utf-8").count("## 配对")
            _notify(f"历史梳理完毕，共识别 {pairs_count} 组潜在问答对。\n文件：{out.name}")
            logger.info(f"群历史 FAQ 已生成 | chat_id={chat_id} | path={out}")
        except Exception as e:
            logger.exception(f"群历史回溯失败 | chat_id={chat_id} | {e}")
            _notify(f"历史记录梳理失败：{str(e)[:120]}")

    threading.Thread(target=_job, name=f"group-backfill-{chat_id[:8]}", daemon=True).start()
