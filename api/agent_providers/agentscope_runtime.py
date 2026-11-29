"""AgentScope runtime backed by the configured DeepSeek model."""

from __future__ import annotations

from typing import Any

from pydantic import SecretStr

from agent_providers.base import (
    AgentChatResult,
    AgentModelConfigurationError,
    AgentProviderConfigError,
)
from config import Settings, get_settings
from models import Agent


class AgentScopeRuntime:
    def __init__(self, agent: Any) -> None:
        self._agent = agent

    async def reply(self, message: str) -> AgentChatResult:
        from agentscope.message import UserMsg

        result = await self._agent.reply(
            UserMsg(name="user", content=message)
        )
        text = result.get_text_content()
        if text is None:
            text = ""
        return AgentChatResult(
            text=text,
            reply_id=getattr(result, "id", None),
        )

    async def close(self) -> None:
        model = getattr(self._agent, "model", None)
        client = getattr(model, "client", None)
        close = getattr(client, "close", None)
        if close is not None:
            await close()


def _max_iters(agent: Agent) -> int:
    config = agent.agentscope_config
    if config is None:
        return 20
    value = config.runtime_config.get("max_iters", 20)
    try:
        return max(1, min(int(value), 100))
    except (TypeError, ValueError):
        return 20


async def build_agentscope_runtime(
    agent: Agent,
    settings: Settings | None = None,
) -> AgentScopeRuntime:
    from agentscope.agent import Agent as ScopeAgent
    from agentscope.agent import ReActConfig
    from agentscope.credential import DeepSeekCredential
    from agentscope.model import DeepSeekChatModel

    settings = settings or get_settings()
    config = agent.agentscope_config
    if config is None:
        raise AgentProviderConfigError("AgentScope 智能体缺少运行配置")
    if (config.model_provider or "").lower() != "deepseek":
        raise AgentProviderConfigError(
            f"暂不支持模型供应商：{config.model_provider}"
        )
    if not config.model_name:
        raise AgentProviderConfigError("AgentScope 智能体缺少模型名称")

    api_key = (
        settings.deepseek_api_key.get_secret_value().strip()
        if isinstance(settings.deepseek_api_key, SecretStr)
        else ""
    )
    if not api_key:
        raise AgentModelConfigurationError(
            "缺少 DEEPSEEK_API_KEY，无法调用真实模型"
        )

    model = DeepSeekChatModel(
        credential=DeepSeekCredential(
            api_key=api_key,
            base_url=settings.deepseek_base_url,
        ),
        model=config.model_name,
        stream=False,
        client_kwargs={"timeout": settings.agent_chat_timeout_seconds},
    )
    runtime_agent = ScopeAgent(
        name=agent.display_name,
        system_prompt=(
            config.system_prompt
            or "你是一个准确、简洁的智能助手。"
        ),
        model=model,
        react_config=ReActConfig(max_iters=_max_iters(agent)),
    )
    return AgentScopeRuntime(runtime_agent)
