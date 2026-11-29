"""Async MySQL and Redis connection management."""

from __future__ import annotations

from collections.abc import AsyncIterator

from redis.asyncio import Redis
from sqlalchemy import MetaData, text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from config import get_settings

settings = get_settings()
REQUIRED_TABLES = (
    "platform_users",
    "agents",
    "agent_sessions",
    "agent_messages",
    "agent_runs",
    "agentscope_agent_configs",
    "external_agent_configs",
    "mcp_server_configs",
    "skill_configs",
    "agent_mcp_servers",
    "agent_skills",
)

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


engine = create_async_engine(
    settings.mysql_url,
    pool_pre_ping=True,
    pool_recycle=1800,
    connect_args={"connect_timeout": settings.mysql_connect_timeout},
)

SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

redis_client = Redis.from_url(
    settings.redis_url,
    encoding="utf-8",
    decode_responses=True,
    socket_connect_timeout=settings.redis_socket_timeout_seconds,
    socket_timeout=settings.redis_socket_timeout_seconds,
)


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency for request-scoped database sessions."""
    async with SessionLocal() as session:
        yield session


async def check_mysql() -> None:
    async with engine.connect() as connection:
        result = await connection.execute(
            text(
                """
                SELECT COUNT(*)
                FROM information_schema.tables
                WHERE table_schema = DATABASE()
                  AND table_name IN (
                    'platform_users',
                    'agents',
                    'agent_sessions',
                    'agent_messages',
                    'agent_runs',
                    'agentscope_agent_configs',
                    'external_agent_configs',
                    'mcp_server_configs',
                    'skill_configs',
                    'agent_mcp_servers',
                    'agent_skills'
                  )
                """
            )
        )
        table_count = result.scalar_one()
        if table_count != len(REQUIRED_TABLES):
            raise RuntimeError(
                f"MySQL schema incomplete: found {table_count}/{len(REQUIRED_TABLES)} tables"
            )


async def check_redis() -> None:
    pong = await redis_client.ping()
    if not pong:
        raise RuntimeError("Redis PING did not return PONG")


async def close_connections() -> None:
    await engine.dispose()
    await redis_client.aclose()
