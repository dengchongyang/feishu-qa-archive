"""飞书消息内容解析（FAQ 提取场景，轻量版）。"""

import json

from loguru import logger


def parse_text(content: str, mentions: list[dict] | None = None) -> str:
    try:
        text = json.loads(content).get("text", "")
        if mentions and text:
            for mention in mentions:
                key = mention.get("key", "")
                name = mention.get("name", "")
                if key and name:
                    text = text.replace(key, f"@{name}")
        return text
    except Exception:
        return ""


def parse_interactive(content: str) -> str:
    try:
        card = json.loads(content)
        parts = []
        title = card.get("title", "") or card.get("header", {}).get("title", {}).get("content", "")
        if title:
            parts.append(title)
        for row in card.get("elements", []):
            if isinstance(row, list):
                for elem in row:
                    tag = elem.get("tag")
                    if tag == "text":
                        parts.append(elem.get("text", ""))
                    elif tag == "a":
                        parts.append(elem.get("text", ""))
            elif isinstance(row, dict):
                tag = row.get("tag")
                if tag == "markdown":
                    parts.append(row.get("content", ""))
                elif tag == "div":
                    text_obj = row.get("text", {})
                    if isinstance(text_obj, dict):
                        parts.append(text_obj.get("content", ""))
                    elif isinstance(text_obj, str):
                        parts.append(text_obj)
        return " ".join(filter(None, parts)) or "[卡片消息]"
    except Exception as e:
        logger.debug(f"解析卡片消息失败: {e}")
        return "[卡片消息]"


def parse_post(content: str, _message_id: str = "", _token: str = "") -> tuple[str, list]:
    try:
        data = json.loads(content)
        texts: list[str] = []

        def extract(obj):
            if isinstance(obj, str):
                return
            if isinstance(obj, list):
                for item in obj:
                    extract(item)
                return
            if isinstance(obj, dict):
                for key in ("text", "title", "content", "user_name"):
                    val = obj.get(key)
                    if isinstance(val, str) and val.strip():
                        texts.append(val.strip())
                    elif val is not None:
                        extract(val)
                if obj.get("tag") == "img":
                    texts.append("[图片]")
                for key, val in obj.items():
                    if key not in ("text", "title", "content", "user_name"):
                        extract(val)

        extract(data)
        return (" ".join(texts) if texts else "[富文本]", [])
    except Exception as e:
        logger.debug(f"解析富文本失败: {e}")
        return "[富文本]", []


def parse_file(content: str, _message_id: str = "", _token: str = "") -> str:
    try:
        file_info = json.loads(content)
        file_name = file_info.get("file_name", "未知文件")
        return f"[文件: {file_name}]"
    except Exception:
        return "[文件]"


def parse_image(_content: str, _message_id: str = "", _token: str = "") -> tuple[str, None]:
    return "[图片]", None
