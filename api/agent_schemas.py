"""Request and response schemas for the agent registry."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import AnyHttpUrl, BaseModel, Field, model_validator

AgentType = Literal["agentscope", "http", "a2a"]
ExternalProtocol = Literal["http", "a2a"]


class AgentscopeConfigInput(BaseModel):
    model_provider: str | None = Field(default=None, max_length=100)
    model_name: str | None = Field(default=None, max_length=200)
    system_prompt: str | None = None
    runtime_config: dict[str, Any] = Field(default_factory=dict)


class ExternalAgentConfigInput(BaseModel):
    protocol: ExternalProtocol
    endpoint: AnyHttpUrl | None = None
    agent_card_url: AnyHttpUrl | None = None
    auth_type: str | None = Field(default=None, max_length=64)
    auth_ref: str | None = Field(default=None, max_length=255)
    timeout_seconds: int = Field(default=30, ge=1, le=600)
    runtime_config: dict[str, Any] = Field(default_factory=dict)


class AgentWrite(BaseModel):
    agent_key: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[a-z0-9][a-z0-9._-]*$",
    )
    display_name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    agent_type: AgentType
    capabilities: list[str] = Field(default_factory=list, max_length=50)
    metadata: dict[str, Any] = Field(default_factory=dict)
    is_enabled: bool = True
    agentscope_config: AgentscopeConfigInput | None = None
    external_config: ExternalAgentConfigInput | None = None

    @model_validator(mode="after")
    def validate_runtime_config(self) -> AgentWrite:
        if self.agent_type == "agentscope":
            if self.agentscope_config is None:
                raise ValueError("AgentScope 智能体必须提供 agentscope_config")
            if self.external_config is not None:
                raise ValueError("AgentScope 智能体不能提供 external_config")
            return self

        if self.external_config is None:
            raise ValueError("外部智能体必须提供 external_config")
        if self.agentscope_config is not None:
            raise ValueError("外部智能体不能提供 agentscope_config")
        if self.external_config.protocol != self.agent_type:
            raise ValueError("external_config.protocol 必须与 agent_type 一致")
        if self.agent_type == "http" and self.external_config.endpoint is None:
            raise ValueError("HTTP 智能体必须提供 endpoint")
        if self.agent_type == "a2a" and self.external_config.agent_card_url is None:
            raise ValueError("A2A 智能体必须提供 agent_card_url")
        return self


class AgentEnabledUpdate(BaseModel):
    is_enabled: bool


class AgentscopeConfigOut(BaseModel):
    model_provider: str | None
    model_name: str | None
    system_prompt: str | None
    runtime_config: dict[str, Any]


class ExternalAgentConfigOut(BaseModel):
    protocol: str
    endpoint: str | None
    agent_card_url: str | None
    auth_type: str | None
    auth_ref: str | None
    timeout_seconds: int
    runtime_config: dict[str, Any]


class AgentOut(BaseModel):
    id: int
    agent_key: str
    display_name: str
    description: str | None
    agent_type: str
    capabilities: list[str]
    metadata: dict[str, Any]
    version: int
    is_enabled: bool
    created_at: datetime
    updated_at: datetime
    agentscope_config: AgentscopeConfigOut | None = None
    external_config: ExternalAgentConfigOut | None = None
