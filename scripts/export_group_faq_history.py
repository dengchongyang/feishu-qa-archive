#!/usr/bin/env python3
"""从飞书群拉取历史消息，生成 FAQ 草稿 Markdown。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def main() -> int:
    p = argparse.ArgumentParser(description="导出群历史 FAQ 草稿（应用机器人身份）")
    p.add_argument("--chat-id", required=True, help="群 chat_id，例如 oc_...")
    p.add_argument("--days", type=int, default=None, help="回溯天数，默认读配置")
    p.add_argument("--max-messages", type=int, default=None, help="最多拉取条数")
    args = p.parse_args()

    from qa_archive import export_faq_markdown_for_chat

    out = export_faq_markdown_for_chat(
        args.chat_id.strip(),
        days=args.days,
        max_messages=args.max_messages,
    )
    print(out.resolve(), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
