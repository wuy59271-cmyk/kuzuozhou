"""Supabase JWT 校验（用户身份）。"""

from __future__ import annotations

import httpx
from dotenv import load_dotenv
from fastapi import Header, HTTPException
from pydantic import SecretStr

from config import get_settings
from supabase_http import create_supabase_client

load_dotenv()

def _require_config() -> tuple[str, str]:
    settings = get_settings()
    service_key = (
        settings.supabase_service_role_key.get_secret_value()
        if isinstance(settings.supabase_service_role_key, SecretStr)
        else ""
    )
    base = settings.supabase_url.rstrip("/")
    if not base or not service_key:
        raise RuntimeError(
            "Supabase URL 或秘密密钥尚未配置"
        )
    return base, service_key


async def get_current_user_id(
    authorization: str | None = Header(default=None),
) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")

    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Empty Bearer token")

    base, apikey = _require_config()
    try:
        async with create_supabase_client() as client:
            resp = await client.get(
                f"{base}/auth/v1/user",
                headers={
                    "Authorization": f"Bearer {token}",
                    "apikey": apikey,
                },
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=503,
            detail="身份服务暂时不可用",
        ) from exc

    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid or expired session")

    data = resp.json()
    user = data.get("user") if isinstance(data, dict) else None
    payload = user if isinstance(user, dict) else data
    if not isinstance(payload, dict):
        raise HTTPException(status_code=401, detail="Invalid auth response")
    uid = payload.get("id")
    if not uid:
        raise HTTPException(status_code=401, detail="User id not in auth response")

    return str(uid)
