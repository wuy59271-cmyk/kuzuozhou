"""Application service for one-turn agent chat."""

from __future__ import annotations

from collections.abc import AsyncIterator
from functools import lru_cache

from agent_providers import get_agent_provider_registry
from agent_providers.base import (
    AgentChatResult,
    AgentHistoryMessage,
    AgentRuntime,
    AgentRuntimeNotSupportedError,
    AgentStreamEvent,
)
from agent_runtime_cache import get_agent_runtime_cache
from models import Agent


class AgentChatService:
    async def _create_runtime(self, agent: Agent) -> AgentRuntime:
        provider = get_agent_provider_registry().get(agent.agent_type)
        if not provider.descriptor().supports_runtime:
            raise AgentRuntimeNotSupportedError(
                f"{agent.agent_type} Provider 暂不支持运行"
            )
        return await provider.build_runtime(agent)

    async def prepare_runtime(
        self,
        agent: Agent,
        *,
        user_id: str,
        session_id: str,
        history: list[AgentHistoryMessage],
    ) -> AgentRuntime:
        cache = get_agent_runtime_cache()
        return await cache.ensure(
            cache.key(user_id, agent.id, session_id),
            lambda: self._create_runtime(agent),
            history,
        )

    def session_guard(
        self,
        agent: Agent,
        *,
        user_id: str,
        session_id: str,
    ):
        cache = get_agent_runtime_cache()
        return cache.session_guard(
            cache.key(user_id, agent.id, session_id)
        )

    async def chat(
        self,
        agent: Agent,
        message: str,
        *,
        user_id: str,
        session_id: str,
        history: list[AgentHistoryMessage],
    ) -> AgentChatResult:
        runtime = await self.prepare_runtime(
            agent,
            user_id=user_id,
            session_id=session_id,
            history=history,
        )
        async with self.session_guard(
            agent,
            user_id=user_id,
            session_id=session_id,
        ):
            return await runtime.reply(message)

    async def stream_chat(
        self,
        agent: Agent,
        message: str,
        *,
        user_id: str,
        session_id: str,
        history: list[AgentHistoryMessage],
    ) -> AsyncIterator[AgentStreamEvent]:
        runtime = await self.prepare_runtime(
            agent,
            user_id=user_id,
            session_id=session_id,
            history=history,
        )
        async with self.session_guard(
            agent,
            user_id=user_id,
            session_id=session_id,
        ):
            async for event in runtime.reply_stream(message):
                yield event


@lru_cache
def get_agent_chat_service() -> AgentChatService:
    return AgentChatService()
