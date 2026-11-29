"""Shared contracts for agent provider adapters."""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import AsyncIterator
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from agent_schemas import AgentWrite
from models import AgentscopeAgentConfig, ExternalAgentConfig


class AgentProviderError(ValueError):
    """Base class for provider resolution and configuration failures."""


class DuplicateAgentProviderError(AgentProviderError):
    pass


class UnknownAgentProviderError(AgentProviderError):
    pass


class AgentProviderConfigError(AgentProviderError):
    pass


class AgentProbeNotSupportedError(AgentProviderError):
    pass


class AgentRuntimeNotSupportedError(AgentProviderError):
    pass


class AgentModelConfigurationError(AgentProviderError):
    pass


@dataclass(frozen=True)
class AgentChatResult:
    text: str
    reply_id: str | None = None


@dataclass(frozen=True)
class AgentHistoryMessage:
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class AgentStreamEvent:
    event_type: str
    data: dict[str, Any]


class AgentRuntime(Protocol):
    async def observe(self, history: list[AgentHistoryMessage]) -> None: ...

    async def reply(self, message: str) -> AgentChatResult: ...

    def reply_stream(self, message: str) -> AsyncIterator[AgentStreamEvent]: ...

    async def close(self) -> None: ...


class ProviderConfigField(BaseModel):
    model_config = ConfigDict(frozen=True)

    key: str = Field(min_length=1)
    label: str = Field(min_length=1)
    help_text: str = Field(min_length=1)
    value_type: Literal[
        "string",
        "integer",
        "boolean",
        "url",
        "json",
        "credential_ref",
    ]
    required: bool = False
    secret: bool = False


class AgentProviderDescriptor(BaseModel):
    model_config = ConfigDict(frozen=True)

    provider_type: str = Field(min_length=1)
    display_name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    capabilities: list[str] = Field(default_factory=list)
    supports_probe: bool = False
    supports_runtime: bool = False
    fields: list[ProviderConfigField] = Field(default_factory=list)


@dataclass(frozen=True)
class ProviderConfigBundle:
    agentscope_config: AgentscopeAgentConfig | None = None
    external_config: ExternalAgentConfig | None = None

    def __post_init__(self) -> None:
        if (self.agentscope_config is None) == (self.external_config is None):
            raise AgentProviderConfigError(
                "Provider 必须且只能生成一种运行配置"
            )


class AgentProvider(Protocol):
    provider_type: str

    def descriptor(self) -> AgentProviderDescriptor: ...

    def validate_config(self, body: AgentWrite) -> None: ...

    def build_config(self, body: AgentWrite) -> ProviderConfigBundle: ...

    async def probe(self, body: AgentWrite) -> None: ...

    async def build_runtime(self, agent: object) -> AgentRuntime: ...

    async def close(self) -> None: ...


def require_agentscope_config(body: AgentWrite) -> None:
    if body.agentscope_config is None:
        raise AgentProviderConfigError(
            "AgentScope 智能体必须提供 agentscope_config"
        )
    if body.external_config is not None:
        raise AgentProviderConfigError(
            "AgentScope 智能体不能提供 external_config"
        )


def require_external_config(body: AgentWrite, protocol: str) -> None:
    config = body.external_config
    if config is None:
        raise AgentProviderConfigError("外部智能体必须提供 external_config")
    if body.agentscope_config is not None:
        raise AgentProviderConfigError("外部智能体不能提供 agentscope_config")
    if config.protocol != protocol:
        raise AgentProviderConfigError(
            "external_config.protocol 必须与智能体类型一致"
        )
    if config.auth_ref is not None and not config.auth_ref.startswith("secret://"):
        raise AgentProviderConfigError("auth_ref 必须使用 secret:// 引用")


async def unsupported_probe(_: AgentWrite) -> None:
    raise AgentProbeNotSupportedError("当前 Provider 尚不支持真实探测")


async def unsupported_runtime(_: object) -> object:
    raise AgentRuntimeNotSupportedError("当前 Provider 尚不支持运行时装配")
