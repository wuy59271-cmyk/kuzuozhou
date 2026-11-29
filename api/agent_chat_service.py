"""Application service for one-turn agent chat."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from functools import lru_cache

from agent_providers import get_agent_provider_registry
from agent_providers.base import (
    AgentChatResult,
    AgentRuntime,
    AgentRuntimeNotSupportedError,
    AgentStreamEvent,
)
from models import Agent

logger = logging.getLogger(__name__)


class AgentChatService:
    async def open_runtime(self, agent: Agent) -> AgentRuntime:
        provider = get_agent_provider_registry().get(agent.agent_type)
        if not provider.descriptor().supports_runtime:
            raise AgentRuntimeNotSupportedError(
                f"{agent.agent_type} Provider 暂不支持运行"
            )
        return await provider.build_runtime(agent)

    async def chat(
        self,
        agent: Agent,
        message: str,
    ) -> AgentChatResult:
        runtime = await self.open_runtime(agent)
        try:
            return await runtime.reply(message)
        finally:
            try:
                await runtime.close()
            except Exception:
                logger.exception(
                    "Agent runtime close failed: agent=%s",
                    agent.agent_key,
                )

    async def stream_chat(
        self,
        agent: Agent,
        message: str,
    ) -> AsyncIterator[AgentStreamEvent]:
        runtime = await self.open_runtime(agent)
        try:
            async for event in runtime.reply_stream(message):
                yield event
        finally:
            try:
                await runtime.close()
            except Exception:
                logger.exception(
                    "Agent stream runtime close failed: agent=%s",
                    agent.agent_key,
                )


@lru_cache
def get_agent_chat_service() -> AgentChatService:
    return AgentChatService()
