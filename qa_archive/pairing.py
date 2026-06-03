"""启发式问答配对逻辑。"""

from __future__ import annotations

import re


def looks_like_question(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return False
    if "?" in t or "？" in t:
        return True
    if re.search(r"(吗|么)[\s。！？…]*$", t):
        return True
    if re.search(
        r"(怎么|如何|为什么|为啥|求助|请问|哪个|哪里|哪样|is there|how to|what is)\b",
        t,
        re.I,
    ):
        return True
    return False


def extract_faq_pairs(messages: list[dict]) -> list[tuple[dict, dict]]:
    """按时间顺序，将「像问题」的用户消息与下一条非系统用户回复配对。"""
    pairs: list[tuple[dict, dict]] = []
    i = 0
    n = len(messages)
    while i < n:
        m = messages[i]
        if m.get("sender_type") == "app":
            i += 1
            continue
        if (m.get("msg_type") or "") == "system":
            i += 1
            continue
        if not looks_like_question(m.get("content") or ""):
            i += 1
            continue
        j = i + 1
        while j < n:
            nxt = messages[j]
            if nxt.get("sender_type") == "app":
                j += 1
                continue
            if (nxt.get("msg_type") or "") == "system":
                j += 1
                continue
            pairs.append((m, nxt))
            break
        i += 1
    return pairs


def sanitize_file_component(name: str) -> str:
    n = (name or "chat").strip() or "chat"
    for c in '<>:"/\\|?*':
        n = n.replace(c, "_")
    return n[:80]
