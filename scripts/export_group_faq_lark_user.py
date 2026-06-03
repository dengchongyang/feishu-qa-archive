#!/usr/bin/env python3
"""
使用 lark-cli 用户身份拉取群消息并生成 FAQ 草稿。

适用：应用机器人不在目标群内时（tenant token 可能返回 230002）。
依赖：已执行 ``lark-cli auth login`` 且当前账号在群内。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _lark_cli_exe() -> str:
    w = shutil.which("lark-cli") or shutil.which("lark-cli.cmd")
    if w:
        return w
    raise FileNotFoundError("未找到 lark-cli，请安装并加入 PATH（需已执行 lark-cli auth login）")


def _run_lark_json(argv: list[str], *, lark: str) -> dict:
    args = [lark, *argv]
    r = subprocess.run(
        args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        shell=False,
        env={**os.environ, "NO_COLOR": "1"},
    )
    if r.returncode != 0:
        raise RuntimeError(f"lark-cli failed {r.returncode}: {r.stderr or r.stdout[:500]}")
    return json.loads(r.stdout or "{}")


def lark_chat_name(chat_id: str, *, lark: str) -> str:
    j = _run_lark_json(
        [
            "im",
            "chats",
            "get",
            "--as",
            "user",
            "--format",
            "json",
            "--params",
            json.dumps({"chat_id": chat_id}, ensure_ascii=False),
        ],
        lark=lark,
    )
    d = j.get("data") or {}
    if isinstance(d, dict) and "name" not in d and "data" in d:
        d = d.get("data") or {}
    name = (d or {}).get("name") if isinstance(d, dict) else None
    return str(name) if name else chat_id[:16]


def lark_list_messages_paginated(
    chat_id: str,
    *,
    start: date,
    end: date,
    max_messages: int,
    lark: str,
) -> list[dict]:
    all_msgs: list[dict] = []
    page_token: str | None = None
    end_param = (end + timedelta(days=1)).isoformat()
    start_param = start.isoformat()

    while len(all_msgs) < max_messages:
        cmd: list[str] = [
            "im",
            "+chat-messages-list",
            "--chat-id",
            chat_id,
            "--as",
            "user",
            "--format",
            "json",
            "--start",
            start_param,
            "--end",
            end_param,
            "--page-size",
            "50",
            "--sort",
            "desc",
        ]
        if page_token:
            cmd.extend(["--page-token", page_token])

        j = _run_lark_json(cmd, lark=lark)
        if not j.get("ok"):
            err = (j.get("error") or {}).get("message") or j
            raise RuntimeError(f"chat-messages-list failed: {err}")

        data = j.get("data") or {}
        batch = data.get("messages") or []
        all_msgs.extend(batch)
        if not data.get("has_more") or not batch:
            break
        page_token = data.get("page_token")
        if not page_token:
            break

    if len(all_msgs) > max_messages:
        all_msgs = all_msgs[:max_messages]
    return all_msgs


def main() -> int:
    p = argparse.ArgumentParser(description="lark-cli 用户身份导出群 FAQ 历史")
    p.add_argument("--chat-id", required=True, help="oc_ 群 ID")
    p.add_argument("--days", type=int, default=365, help="自今天往前 N 天")
    p.add_argument("--max-messages", type=int, default=10000, help="最多条数")
    args = p.parse_args()
    chat_id = args.chat_id.strip()
    lark = _lark_cli_exe()

    end = date.today()
    start = end - timedelta(days=args.days)

    from qa_archive import export_faq_markdown_from_lark_cli_messages

    name = lark_chat_name(chat_id, lark=lark)
    msgs = lark_list_messages_paginated(
        chat_id, start=start, end=end, max_messages=args.max_messages, lark=lark
    )
    out = export_faq_markdown_from_lark_cli_messages(msgs, name)
    print(str(out.resolve()), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
