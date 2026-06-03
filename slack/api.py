"""Slack Web API 请求封装。"""

from __future__ import annotations

from loguru import logger

from network import get_http_client, request_with_retry
from slack.auth import get_bot_token

SLACK_API_BASE = "https://slack.com/api"


def slack_api(
    method: str,
    *,
    params: dict | None = None,
    json_body: dict | None = None,
    timeout: float = 30,
) -> dict:
    """调用 Slack Web API，失败时抛出 RuntimeError。"""
    token = get_bot_token()
    url = f"{SLACK_API_BASE}/{method}"
    headers = {"Authorization": f"Bearer {token}"}

    if json_body is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
        resp = request_with_retry(
            get_http_client(),
            "POST",
            url,
            request_name=f"Slack {method}",
            headers=headers,
            json=json_body,
            timeout=timeout,
        )
    else:
        resp = request_with_retry(
            get_http_client(),
            "GET",
            url,
            request_name=f"Slack {method}",
            headers=headers,
            params=params or {},
            timeout=timeout,
        )

    data = resp.json()
    if not data.get("ok"):
        err = data.get("error", "unknown_error")
        logger.warning(f"Slack API 错误 | method={method} | error={err}")
        raise RuntimeError(f"Slack API {method} 失败: {err}")
    return data
