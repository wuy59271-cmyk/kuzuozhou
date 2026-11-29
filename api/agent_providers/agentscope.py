"""Provider for agents created and executed by AgentScope."""

from __future__ import annotations

from agent_providers.base import (
    AgentProviderDescriptor,
    AgentProviderConfigError,
    AgentRuntime,
    ProviderConfigBundle,
    ProviderConfigField,
    require_agentscope_config,
)
from agent_schemas import AgentWrite
from config import Settings
from models import Agent, AgentscopeAgentConfig


class AgentscopeProvider:
    provider_type = "agentscope"

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings

    def descriptor(self) -> AgentProviderDescriptor:
        return AgentProviderDescriptor(
            provider_type=self.provider_type,
            display_name="AgentScope",
            description="由苦作舟登记并使用 AgentScope 装配的内部智能体",
            capabilities=["configuration", "chat"],
            supports_probe=False,
            supports_runtime=True,
            fields=[
                ProviderConfigField(
                    key="model_provider",
                    label="模型供应商",
                    help_text="例如 deepseek；后续由模型网关负责实际调用",
                    value_type="string",
                ),
                ProviderConfigField(
                    key="model_name",
                    label="模型名称",
                    help_text="AgentScope 运行时可用的注册模型名称",
                    value_type="string",
                ),
                ProviderConfigField(
                    key="system_prompt",
                    label="系统提示词",
                    help_text="定义智能体职责、边界和回答方式",
                    value_type="string",
                ),
                ProviderConfigField(
                    key="runtime_config",
                    label="运行参数",
                    help_text="最大迭代次数等 AgentScope 参数",
                    value_type="json",
                ),
            ],
        )

    def validate_config(self, body: AgentWrite) -> None:
        require_agentscope_config(body)
        config = body.agentscope_config
        if config is None:
            return
        if (config.model_provider or "").lower() != "deepseek":
            raise AgentProviderConfigError(
                f"暂不支持模型供应商：{config.model_provider}"
            )
        if not config.model_name:
            raise AgentProviderConfigError(
                "AgentScope 智能体必须提供模型名称"
            )

    def build_config(self, body: AgentWrite) -> ProviderConfigBundle:
        self.validate_config(body)
        config = body.agentscope_config
        if config is None:
            raise AgentProviderConfigError("缺少 AgentScope 配置")
        return ProviderConfigBundle(
            agentscope_config=AgentscopeAgentConfig(
                model_provider=config.model_provider,
                model_name=config.model_name,
                system_prompt=config.system_prompt,
                runtime_config=config.runtime_config,
            )
        )

    async def probe(self, body: AgentWrite) -> None:
        from agent_providers.base import unsupported_probe

        await unsupported_probe(body)

    async def build_runtime(self, agent: Agent) -> AgentRuntime:
        from agent_providers.agentscope_runtime import (
            build_agentscope_runtime,
        )

        return await build_agentscope_runtime(agent, self._settings)

    async def close(self) -> None:
        return None
