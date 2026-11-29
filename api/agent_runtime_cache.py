"""Process-local AgentScope runtime cache keyed by user, agent, and session."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from functools import lru_cache
from time import monotonic

from agent_providers.base import AgentHistoryMessage, AgentRuntime
from config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class RuntimeEntry:
    runtime: AgentRuntime
    last_used: float


class AgentRuntimeCache:
    def __init__(self) -> None:
        self._entries: dict[tuple[str, int, str], RuntimeEntry] = {}
        self._locks: dict[tuple[str, int, str], asyncio.Lock] = {}
        self._sweep_task: asyncio.Task | None = None

    @staticmethod
    def key(user_id: str, agent_id: int, session_id: str):
        return user_id, agent_id, session_id

    @asynccontextmanager
    async def session_guard(
        self,
        key: tuple[str, int, str],
    ) -> AsyncIterator[None]:
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            yield

    async def ensure(
        self,
        key: tuple[str, int, str],
        factory: Callable[[], Awaitable[AgentRuntime]],
        history: list[AgentHistoryMessage],
    ) -> AgentRuntime:
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            now = monotonic()
            entry = self._entries.get(key)
            ttl = get_settings().agent_runtime_idle_ttl_seconds
            if entry is not None and now - entry.last_used > ttl:
                self._entries.pop(key, None)
                await self._close_entry(entry)
                entry = None
            if entry is None:
                runtime = await factory()
                try:
                    await runtime.observe(history)
                except Exception:
                    await self._close_runtime(runtime)
                    raise
                entry = RuntimeEntry(runtime=runtime, last_used=now)
                self._entries[key] = entry
            else:
                entry.last_used = now
            return entry.runtime

    async def invalidate(self, key: tuple[str, int, str]) -> None:
        entry = self._entries.pop(key, None)
        if entry is not None:
            await self._close_entry(entry)

    async def start(self) -> None:
        if self._sweep_task is not None:
            return
        self._sweep_task = asyncio.create_task(
            self._sweep_loop(),
            name="agent-runtime-cache-sweep",
        )

    async def _sweep_loop(self) -> None:
        while True:
            await asyncio.sleep(
                max(
                    1,
                    get_settings().agent_runtime_sweep_interval_seconds,
                )
            )
            now = monotonic()
            ttl = get_settings().agent_runtime_idle_ttl_seconds
            stale = [
                (key, entry)
                for key, entry in self._entries.items()
                if now - entry.last_used > ttl
            ]
            for key, entry in stale:
                if self._entries.get(key) is entry:
                    self._entries.pop(key, None)
                    await self._close_entry(entry)

    async def close_all(self) -> None:
        task = self._sweep_task
        self._sweep_task = None
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        entries = list(self._entries.values())
        self._entries.clear()
        for entry in entries:
            await self._close_entry(entry)

    @staticmethod
    async def _close_entry(entry: RuntimeEntry) -> None:
        await AgentRuntimeCache._close_runtime(entry.runtime)

    @staticmethod
    async def _close_runtime(runtime: AgentRuntime) -> None:
        try:
            await runtime.close()
        except Exception:
            logger.exception("Agent runtime cache close failed")


@lru_cache
def get_agent_runtime_cache() -> AgentRuntimeCache:
    return AgentRuntimeCache()
