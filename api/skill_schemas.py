"""Request and response schemas for skill configuration."""

from __future__ import annotations

from datetime import datetime
from pathlib import PurePosixPath
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SkillWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill_key: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[a-z0-9][a-z0-9._-]*$",
    )
    display_name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    source_path: str | None = Field(default=None, max_length=1000)
    instructions: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    is_enabled: bool = True

    @field_validator("source_path")
    @classmethod
    def validate_source_path(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.replace("\\", "/").strip()
        path = PurePosixPath(normalized)
        if (
            not normalized
            or path.is_absolute()
            or ".." in path.parts
            or (len(normalized) >= 2 and normalized[1] == ":")
        ):
            raise ValueError("source_path 必须是相对路径")
        return normalized


class SkillEnabledUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_enabled: bool


class SkillAttachedOut(BaseModel):
    skill_key: str
    display_name: str
    description: str | None


class SkillOut(BaseModel):
    id: int
    skill_key: str
    display_name: str
    description: str | None
    source_path: str | None
    instructions: str | None
    config: dict[str, Any]
    is_enabled: bool
    created_at: datetime
    updated_at: datetime
