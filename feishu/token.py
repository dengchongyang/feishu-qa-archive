"""飞书 tenant_access_token 管理。"""

import time

import httpx
from loguru import logger

from config import settings
from network import get_feishu_client, request_with_retry


class TokenManager:
    _token: str | None = None
    _expires_at: float = 0
    TOKEN_URL = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    _client = get_feishu_client()

    @classmethod
    def get_token(cls) -> str:
        if cls._token and time.time() < cls._expires_at - 1200:
            return cls._token

        if not settings.feishu_app_id or not settings.feishu_app_secret:
            raise RuntimeError("请配置 FEISHU_APP_ID 与 FEISHU_APP_SECRET")

        logger.info("正在获取 tenant_access_token...")
        try:
            resp = request_with_retry(
                cls._client,
                "POST",
                cls.TOKEN_URL,
                request_name="获取 tenant_access_token",
                json={
                    "app_id": settings.feishu_app_id,
                    "app_secret": settings.feishu_app_secret,
                },
                headers={"Content-Type": "application/json"},
                timeout=10,
            )
            data = resp.json()
            if data.get("code") != 0:
                raise RuntimeError(f"获取 token 失败: {data.get('msg')}")

            cls._token = data["tenant_access_token"]
            ttl = data.get("expire", 7200)
            cls._expires_at = time.time() + ttl
            logger.info(f"获取 token 成功，有效期 {ttl} 秒")
            return cls._token
        except httpx.HTTPError as e:
            raise RuntimeError(f"获取 token 失败: {e}") from e

    @classmethod
    def clear_cache(cls) -> None:
        cls._token = None
        cls._expires_at = 0
