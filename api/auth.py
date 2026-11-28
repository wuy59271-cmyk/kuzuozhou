"""Supabase JWT 校验（用户身份）。"""

from __future__ import annotations

import os
from functools import lru_cache

import httpx
from dotenv import load_dotenv
from fastapi import Header, HTTPException

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")


@lru_cache
def _require_config() -> tuple[str, str]:
    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        raise RuntimeError(
            "Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in api/.env"
        )
    return SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY


async def get_current_user_id(
    authorization: str | None = Header(default=None),
) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")

    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Empty Bearer token")

    base, apikey = _require_config()
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            f"{base}/auth/v1/user",
            headers={
                "Authorization": f"Bearer {token}",
                "apikey": apikey,
            },
        )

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
