"""user_progress 读写（Supabase PostgREST + service role）。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from auth import _require_config
from supabase_http import create_supabase_client


def _headers() -> dict[str, str]:
    _, apikey = _require_config()
    return {
        "apikey": apikey,
        "Authorization": f"Bearer {apikey}",
        "Content-Type": "application/json",
    }


async def list_progress(user_id: str) -> list[dict[str, Any]]:
    base, _ = _require_config()
    url = f"{base}/rest/v1/user_progress"
    params = {
        "user_id": f"eq.{user_id}",
        "select": "user_id,item_id,status,read_at,created_at,updated_at",
    }
    async with create_supabase_client() as client:
        resp = await client.get(url, headers=_headers(), params=params)
    if resp.status_code != 200:
        raise RuntimeError(f"list_progress failed: {resp.status_code} {resp.text}")
    return resp.json()


async def upsert_progress(
    user_id: str,
    item_id: str,
    status: str,
) -> dict[str, Any]:
    base, _ = _require_config()
    now = datetime.now(timezone.utc).isoformat()
    row = {
        "user_id": user_id,
        "item_id": item_id,
        "status": status,
        "read_at": now if status == "completed" else None,
        "updated_at": now,
    }
    headers = {
        **_headers(),
        "Prefer": "resolution=merge-duplicates,return=representation",
    }
    async with create_supabase_client() as client:
        resp = await client.post(
            f"{base}/rest/v1/user_progress",
            headers=headers,
            params={"on_conflict": "user_id,item_id"},
            json=row,
        )
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"upsert_progress failed: {resp.status_code} {resp.text}")
    data = resp.json()
    if isinstance(data, list) and data:
        return data[0]
    if isinstance(data, dict):
        return data
    return row
