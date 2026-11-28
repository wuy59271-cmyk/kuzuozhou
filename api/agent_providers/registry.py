"""Registry for discovering and validating agent providers."""

from __future__ import annotations

from collections.abc import Iterable
from functools import lru_cache

from agent_providers.a2a import A2aAgentProvider
from agent_providers.agentscope import AgentscopeProvider
from agent_providers.base import (
    AgentProvider,
    AgentProviderDescriptor,
    DuplicateAgentProviderError,
    UnknownAgentProviderError,
)
from agent_providers.http_agent import HttpAgentProvider
from agent_schemas import AgentWrite


def _normalize_provider_type(value: str) -> str:
    return value.strip().lower()


class AgentProviderRegistry:
    def __init__(self, providers: Iterable[AgentProvider]) -> None:
        self._providers: dict[str, AgentProvider] = {}
        for provider in providers:
            self.register(provider)

    def register(self, provider: AgentProvider) -> None:
        provider_type = _normalize_provider_type(provider.provider_type)
        if not provider_type:
            raise ValueError("Provider 类型不能为空")
        if provider_type in self._providers:
            raise DuplicateAgentProviderError(
                f"Provider 类型重复：{provider_type}"
            )

        descriptor = provider.descriptor()
        self._validate_descriptor(descriptor, provider_type)
        self._providers[provider_type] = provider

    @staticmethod
    def _validate_descriptor(
        descriptor: AgentProviderDescriptor,
        provider_type: str,
    ) -> None:
        if _normalize_provider_type(descriptor.provider_type) != provider_type:
            raise ValueError("Descriptor 类型必须与 Provider 类型一致")
        field_keys = [field.key for field in descriptor.fields]
        if len(field_keys) != len(set(field_keys)):
            raise ValueError(f"Provider {provider_type} 的字段 key 重复")
        for field in descriptor.fields:
            if field.secret and field.value_type != "credential_ref":
                raise ValueError(
                    f"Provider {provider_type} 的敏感字段必须使用凭据引用"
                )

    def get(self, provider_type: str) -> AgentProvider:
        normalized = _normalize_provider_type(provider_type)
        provider = self._providers.get(normalized)
        if provider is None:
            raise UnknownAgentProviderError(
                f"不支持的智能体 Provider：{provider_type}"
            )
        return provider

    def validate(self, body: AgentWrite) -> AgentProvider:
        provider = self.get(body.agent_type)
        provider.validate_config(body)
        return provider

    def descriptors(self) -> list[AgentProviderDescriptor]:
        return [
            provider.descriptor()
            for provider in sorted(
                self._providers.values(),
                key=lambda item: item.provider_type,
            )
        ]


@lru_cache
def get_agent_provider_registry() -> AgentProviderRegistry:
    return AgentProviderRegistry(
        [
            AgentscopeProvider(),
            HttpAgentProvider(),
            A2aAgentProvider(),
        ]
    )
