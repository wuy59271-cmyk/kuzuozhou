"""Request and response schemas for the agent registry."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field

from mcp_schemas import McpAttachedOut
from skill_schemas import SkillAttachedOut

AgentType = Literal["agentscope", "http", "a2a"]
ExternalProtocol = Literal["http", "a2a"]


class StrictInputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AgentscopeConfigInput(StrictInputModel):
    model_provider: str | None = Field(default=None, max_length=100)
    model_name: str | None = Field(default=None, max_length=200)
    system_prompt: str | None = None
    runtime_config: dict[str, Any] = Field(default_factory=dict)


class ExternalAgentConfigInput(StrictInputModel):
    protocol: ExternalProtocol
    endpoint: AnyHttpUrl | None = None
    agent_card_url: AnyHttpUrl | None = None
    auth_type: str | None = Field(default=None, max_length=64)
    auth_ref: str | None = Field(default=None, max_length=255)
    timeout_seconds: int = Field(default=30, ge=1, le=600)
    runtime_config: dict[str, Any] = Field(default_factory=dict)


class AgentWrite(StrictInputModel):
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

class AgentEnabledUpdate(StrictInputModel):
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
    mcp_servers: list[McpAttachedOut] = Field(default_factory=list)
    skills: list[SkillAttachedOut] = Field(default_factory=list)
