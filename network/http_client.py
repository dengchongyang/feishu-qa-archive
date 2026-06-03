"""共享 HTTP 客户端与重试逻辑。"""

from __future__ import annotations

import threading
import time

import httpx
from loguru import logger

from config import settings

_client_lock = threading.Lock()
_http_client: httpx.Client | None = None

_RETRYABLE_STATUS_CODES = {408, 425, 429, 500, 502, 503, 504}
_RETRYABLE_EXCEPTIONS = (
    httpx.TimeoutException,
    httpx.NetworkError,
    httpx.ProtocolError,
    httpx.RemoteProtocolError,
    httpx.ReadError,
    httpx.WriteError,
)


def _build_client() -> httpx.Client:
    return httpx.Client(
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=10, keepalive_expiry=30),
        follow_redirects=True,
        trust_env=settings.http_trust_env,
    )


def get_http_client() -> httpx.Client:
    global _http_client
    if _http_client is None:
        with _client_lock:
            if _http_client is None:
                _http_client = _build_client()
    return _http_client


def get_feishu_client() -> httpx.Client:
    """兼容旧名，与 get_http_client 共用同一连接池。"""
    return get_http_client()


def request_with_retry(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    request_name: str,
    timeout: float | httpx.Timeout,
    retry_attempts: int | None = None,
    retry_backoff_seconds: float | None = None,
    **kwargs,
) -> httpx.Response:
    attempts = retry_attempts or settings.http_retry_attempts
    backoff = retry_backoff_seconds if retry_backoff_seconds is not None else settings.http_retry_backoff_seconds

    last_error: Exception | None = None
    response: httpx.Response | None = None

    for attempt in range(1, attempts + 1):
        try:
            response = client.request(method, url, timeout=timeout, **kwargs)
            if response.status_code in _RETRYABLE_STATUS_CODES and attempt < attempts:
                retry_after = _parse_retry_after_seconds(response)
                sleep_seconds = retry_after if retry_after is not None else backoff * attempt
                logger.warning(
                    f"{request_name} 返回可重试状态码 | status={response.status_code} | attempt={attempt}/{attempts}"
                )
                time.sleep(sleep_seconds)
                continue

            response.raise_for_status()
            return response
        except httpx.HTTPStatusError as e:
            response = e.response
            if response is not None and response.status_code in _RETRYABLE_STATUS_CODES and attempt < attempts:
                retry_after = _parse_retry_after_seconds(response)
                sleep_seconds = retry_after if retry_after is not None else backoff * attempt
                logger.warning(
                    f"{request_name} HTTP 状态重试 | status={response.status_code} | attempt={attempt}/{attempts}"
                )
                time.sleep(sleep_seconds)
                last_error = e
                continue
            raise
        except _RETRYABLE_EXCEPTIONS as e:
            last_error = e
            if attempt >= attempts:
                break
            logger.warning(f"{request_name} 网络重试 | attempt={attempt}/{attempts} | error={e}")
            time.sleep(backoff * attempt)

    if last_error:
        raise last_error
    if response is not None:
        response.raise_for_status()
        return response
    raise RuntimeError(f"{request_name} 请求失败，未获得响应")


def _parse_retry_after_seconds(response: httpx.Response) -> float | None:
    retry_after = response.headers.get("Retry-After")
    if not retry_after:
        return None
    try:
        return max(float(retry_after), 0.0)
    except ValueError:
        return None
