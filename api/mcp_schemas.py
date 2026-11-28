"""Request and response schemas for MCP server configuration."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, model_validator

McpTransport = Literal["stdio", "http"]

_SENSITIVE_KEYS = {
    "authorization",
    "cookie",
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "access_token",
    "refresh_token",
    "private_key",
    "client_secret",
}


def _is_sensitive_name(name: str) -> bool:
    normalized = name.strip().lower().replace("-", "_").replace(".", "_")
    return normalized in _SENSITIVE_KEYS or normalized.endswith(
        (
            "_api_key",
            "_access_key",
            "_secret_key",
            "_private_key",
            "_password",
            "_token",
        )
    )


def _find_sensitive_key(value: Any) -> str | None:
    if isinstance(value, dict):
        for key, child in value.items():
            if _is_sensitive_name(str(key)):
                return str(key)
            found = _find_sensitive_key(child)
            if found is not None:
                return found
    elif isinstance(value, list):
        for child in value:
            found = _find_sensitive_key(child)
            if found is not None:
                return found
    return None


class McpServerWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mcp_key: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[a-z0-9][a-z0-9._-]*$",
    )
    display_name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    transport: McpTransport
    command: str | None = Field(default=None, max_length=500)
    url: AnyHttpUrl | None = None
    args: list[str] = Field(default_factory=list)
    environment: dict[str, str] = Field(default_factory=dict)
    headers: dict[str, str] = Field(default_factory=dict)
    secret_environment: dict[str, str] | None = None
    secret_headers: dict[str, str] | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    is_enabled: bool = True

    @model_validator(mode="after")
    def validate_connection(self) -> McpServerWrite:
        if self.transport == "stdio":
            if not self.command:
                raise ValueError("stdio MCP 必须提供 command")
            if self.url is not None:
                raise ValueError("stdio MCP 不能提供 url")
        else:
            if self.url is None:
                raise ValueError("HTTP MCP 必须提供 url")
            if self.command:
                raise ValueError("HTTP MCP 不能提供 command")

        for section in (self.environment, self.headers):
            for key in section:
                if _is_sensitive_name(key):
                    raise ValueError(
                        f"敏感字段 {key} 必须放入 secret_environment 或 secret_headers"
                    )

        for section_name, section in (
            ("secret_environment", self.secret_environment or {}),
            ("secret_headers", self.secret_headers or {}),
        ):
            for key, value in section.items():
                if not value.startswith("secret://"):
                    raise ValueError(
                        f"{section_name}.{key} 必须使用 secret:// 引用"
                    )

        if set(self.environment) & set(self.secret_environment or {}):
            raise ValueError("environment 与 secret_environment 的 key 不能重复")
        if set(self.headers) & set(self.secret_headers or {}):
            raise ValueError("headers 与 secret_headers 的 key 不能重复")
        sensitive_key = _find_sensitive_key(self.config)
        if sensitive_key is not None:
            raise ValueError(
                f"config 中的敏感字段 {sensitive_key} 不能保存明文"
            )
        return self


class McpServerEnabledUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_enabled: bool


class McpAttachedOut(BaseModel):
    mcp_key: str
    display_name: str
    description: str | None
    transport: str


class McpServerOut(BaseModel):
    id: int
    mcp_key: str
    display_name: str
    description: str | None
    transport: str
    command: str | None
    url: str | None
    args: list[str]
    environment: dict[str, str]
    headers: dict[str, str]
    secret_environment_keys: list[str]
    secret_header_keys: list[str]
    config: dict[str, Any]
    is_enabled: bool
    created_at: datetime
    updated_at: datetime
