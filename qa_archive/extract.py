"""从 Agent / API 响应 JSON 中尽力提取可读回复文本。"""

from __future__ import annotations

from typing import Any


def extract_agent_reply_text(status_data: dict[str, Any] | None) -> str:
    if not status_data:
        return ""

    def walk(obj: Any, depth: int = 0) -> str:
        if depth > 8:
            return ""
        if isinstance(obj, str) and len(obj.strip()) > 40:
            return obj.strip()
        if isinstance(obj, dict):
            for key in (
                "summary",
                "finalMessage",
                "message",
                "result",
                "output",
                "answer",
                "text",
                "content",
                "description",
            ):
                v = obj.get(key)
                if isinstance(v, str) and len(v.strip()) > 15:
                    return v.strip()
            for v in obj.values():
                got = walk(v, depth + 1)
                if got:
                    return got
        if isinstance(obj, list):
            for item in obj:
                got = walk(item, depth + 1)
                if got:
                    return got
        return ""

    text = walk(status_data)
    if text:
        return text[:8000]

    target = status_data.get("target") if isinstance(status_data, dict) else None
    if isinstance(target, dict):
        for key in ("url", "message", "error"):
            v = target.get(key)
            if isinstance(v, str) and v.strip():
                return v.strip()[:8000]
    return ""
