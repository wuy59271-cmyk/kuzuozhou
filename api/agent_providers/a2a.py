"""Provider for external A2A agents."""

from __future__ import annotations

from agent_providers.base import (
    AgentProviderConfigError,
    AgentProviderDescriptor,
    ProviderConfigBundle,
    ProviderConfigField,
    require_external_config,
)
from agent_schemas import AgentWrite
from models import ExternalAgentConfig


class A2aAgentProvider:
    provider_type = "a2a"

    def descriptor(self) -> AgentProviderDescriptor:
        return AgentProviderDescriptor(
            provider_type=self.provider_type,
            display_name="A2A 智能体",
            description="通过标准 Agent Card 和 A2A 协议接入的外部智能体",
            capabilities=["configuration"],
            supports_probe=False,
            supports_runtime=False,
            fields=[
                ProviderConfigField(
                    key="agent_card_url",
                    label="Agent Card 地址",
                    help_text="外部智能体公开的 A2A Agent Card URL",
                    value_type="url",
                    required=True,
                ),
                ProviderConfigField(
                    key="auth_type",
                    label="认证类型",
                    help_text="Agent Card 声明的认证协议",
                    value_type="string",
                ),
                ProviderConfigField(
                    key="auth_ref",
                    label="凭据引用",
                    help_text="必须使用 secret:// 安全引用，不能填写明文密钥",
                    value_type="credential_ref",
                    secret=True,
                ),
                ProviderConfigField(
                    key="timeout_seconds",
                    label="超时时间",
                    help_text="单次 A2A 调用的总超时秒数",
                    value_type="integer",
                ),
            ],
        )

    def validate_config(self, body: AgentWrite) -> None:
        require_external_config(body, self.provider_type)
        config = body.external_config
        if config is None or config.agent_card_url is None:
            raise AgentProviderConfigError(
                "A2A 智能体必须提供 agent_card_url"
            )

    def build_config(self, body: AgentWrite) -> ProviderConfigBundle:
        self.validate_config(body)
        config = body.external_config
        if config is None or config.agent_card_url is None:
            raise AgentProviderConfigError("缺少 A2A 智能体配置")
        return ProviderConfigBundle(
            external_config=ExternalAgentConfig(
                protocol=self.provider_type,
                endpoint=(
                    str(config.endpoint) if config.endpoint is not None else None
                ),
                agent_card_url=str(config.agent_card_url),
                auth_type=config.auth_type,
                auth_ref=config.auth_ref,
                timeout_seconds=config.timeout_seconds,
                runtime_config=config.runtime_config,
            )
        )

    async def probe(self, body: AgentWrite) -> None:
        from agent_providers.base import unsupported_probe

        await unsupported_probe(body)

    async def build_runtime(self, agent: object) -> object:
        from agent_providers.base import unsupported_runtime

        return await unsupported_runtime(agent)

    async def close(self) -> None:
        return None
