"""Deep health checks for the API and its required dependencies."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from time import perf_counter
from typing import Literal

from pydantic import BaseModel

from config import get_settings
from database import check_mysql, check_redis

settings = get_settings()


class ServiceHealth(BaseModel):
    status: Literal["ok"]
    name: str
    version: str


class DependencyHealth(BaseModel):
    status: Literal["ok", "error"]
    latency_ms: float | None = None
    error: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: ServiceHealth
    mysql: DependencyHealth
    redis: DependencyHealth
    checked_at: datetime


async def _probe(check: Callable[[], Awaitable[None]]) -> DependencyHealth:
    started_at = perf_counter()
    try:
        async with asyncio.timeout(settings.health_check_timeout_seconds):
            await check()
    except Exception as exc:
        message = str(exc).strip()
        detail = message.splitlines()[0][:300] if message else type(exc).__name__
        return DependencyHealth(
            status="error",
            latency_ms=round((perf_counter() - started_at) * 1000, 2),
            error=detail,
        )

    return DependencyHealth(
        status="ok",
        latency_ms=round((perf_counter() - started_at) * 1000, 2),
    )


async def get_health() -> tuple[HealthResponse, int]:
    mysql, redis = await asyncio.gather(
        _probe(check_mysql),
        _probe(check_redis),
    )
    healthy = mysql.status == "ok" and redis.status == "ok"
    response = HealthResponse(
        status="ok" if healthy else "degraded",
        service=ServiceHealth(
            status="ok",
            name=settings.app_name,
            version=settings.app_version,
        ),
        mysql=mysql,
        redis=redis,
        checked_at=datetime.now(timezone.utc),
    )
    return response, 200 if healthy else 503
