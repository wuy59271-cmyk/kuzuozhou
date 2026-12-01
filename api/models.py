"""Database models for agent, MCP, and skill configuration."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


agent_mcp_servers = Table(
    "agent_mcp_servers",
    Base.metadata,
    Column(
        "agent_id",
        Integer,
        ForeignKey("agents.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "mcp_server_id",
        Integer,
        ForeignKey("mcp_server_configs.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


agent_skills = Table(
    "agent_skills",
    Base.metadata,
    Column(
        "agent_id",
        Integer,
        ForeignKey("agents.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "skill_id",
        Integer,
        ForeignKey("skill_configs.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )


class PlatformUser(TimestampMixin, Base):
    __tablename__ = "platform_users"

    user_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        Index("ix_platform_users_role", "role"),
        Index("ix_platform_users_enabled", "is_enabled"),
    )


class Agent(TimestampMixin, Base):
    __tablename__ = "agents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    agent_type: Mapped[str] = mapped_column(String(32), nullable=False)
    capabilities: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    extra_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSON,
        default=dict,
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    agentscope_config: Mapped[AgentscopeAgentConfig | None] = relationship(
        back_populates="agent",
        cascade="all, delete-orphan",
        single_parent=True,
        uselist=False,
        lazy="selectin",
    )
    external_config: Mapped[ExternalAgentConfig | None] = relationship(
        back_populates="agent",
        cascade="all, delete-orphan",
        single_parent=True,
        uselist=False,
        lazy="selectin",
    )
    mcp_servers: Mapped[list[McpServerConfig]] = relationship(
        secondary=agent_mcp_servers,
        back_populates="agents",
        lazy="selectin",
    )
    skills: Mapped[list[SkillConfig]] = relationship(
        secondary=agent_skills,
        back_populates="agents",
        lazy="selectin",
    )
    sessions: Mapped[list[AgentSession]] = relationship(
        back_populates="agent",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_agents_enabled", "is_enabled"),
        Index("ix_agents_type", "agent_type"),
    )


class AgentscopeAgentConfig(TimestampMixin, Base):
    __tablename__ = "agentscope_agent_configs"

    agent_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("agents.id", ondelete="CASCADE"),
        primary_key=True,
    )
    model_provider: Mapped[str | None] = mapped_column(String(100))
    model_name: Mapped[str | None] = mapped_column(String(200))
    system_prompt: Mapped[str | None] = mapped_column(Text)
    runtime_config: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )

    agent: Mapped[Agent] = relationship(back_populates="agentscope_config")


class ExternalAgentConfig(TimestampMixin, Base):
    __tablename__ = "external_agent_configs"

    agent_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("agents.id", ondelete="CASCADE"),
        primary_key=True,
    )
    protocol: Mapped[str] = mapped_column(String(32), nullable=False)
    endpoint: Mapped[str | None] = mapped_column(String(1000))
    agent_card_url: Mapped[str | None] = mapped_column(String(1000))
    auth_type: Mapped[str | None] = mapped_column(String(64))
    auth_ref: Mapped[str | None] = mapped_column(String(255))
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    runtime_config: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )

    agent: Mapped[Agent] = relationship(back_populates="external_config")

    __table_args__ = (
        Index("ix_external_agent_configs_protocol", "protocol"),
    )


class AgentSession(TimestampMixin, Base):
    __tablename__ = "agent_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    agent_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(
        String(200),
        default="新对话",
        nullable=False,
    )
    current_item_id: Mapped[str | None] = mapped_column(String(100), nullable=True)

    agent: Mapped[Agent] = relationship(back_populates="sessions")
    messages: Mapped[list[AgentMessage]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="AgentMessage.id",
    )
    runs: Mapped[list[AgentRun]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_agent_sessions_user_agent", "user_id", "agent_id"),
    )


class AgentMessage(Base):
    __tablename__ = "agent_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("agent_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    run_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    reply_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    session: Mapped[AgentSession] = relationship(back_populates="messages")


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("agent_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    agent_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("agents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(16),
        default="running",
        nullable=False,
        index=True,
    )
    model_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    session: Mapped[AgentSession] = relationship(back_populates="runs")


class QuizAttempt(Base):
    """一次测验提交。score 是本次答对题数，不存进度百分比。"""

    __tablename__ = "quiz_attempts"

    attempt_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    item_id: Mapped[str] = mapped_column(String(100), nullable=False)
    quiz_id: Mapped[str] = mapped_column(String(100), nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    answers: Mapped[list[QuizAnswer]] = relationship(
        back_populates="attempt",
        cascade="all, delete-orphan",
        order_by="QuizAnswer.question_id",
        lazy="selectin",
    )

    __table_args__ = (
        Index(
            "ix_quiz_attempts_user_item_submitted",
            "user_id",
            "item_id",
            "submitted_at",
        ),
    )


class QuizAnswer(Base):
    """某次答卷中的一道题。"""

    __tablename__ = "quiz_answers"

    attempt_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("quiz_attempts.attempt_id", ondelete="CASCADE"),
        primary_key=True,
    )
    question_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    attempt: Mapped[QuizAttempt] = relationship(back_populates="answers")

    __table_args__ = (
        Index("ix_quiz_answers_user_id", "user_id"),
    )


class LearnerConcept(Base):
    """知识点状态。没有行表示 not_covered，因此不存该状态。"""

    __tablename__ = "learner_concepts"

    user_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    concept_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    item_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('covered', 'needs_review')",
            name="status",
        ),
        Index("ix_learner_concepts_user_item", "user_id", "item_id"),
    )


class LearnerStuckPoint(Base):
    """学习者卡住的点。"""

    __tablename__ = "learner_stuck_points"

    stuck_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), nullable=False)
    summary: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    item_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    concept_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('open', 'resolved')",
            name="status",
        ),
        Index("ix_learner_stuck_points_user_status", "user_id", "status"),
    )


class TeachingPreference(Base):
    """每位用户当前生效的一份讲解偏好。更新即替换。"""

    __tablename__ = "teaching_preferences"

    user_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    explanation_style: Mapped[str] = mapped_column(String(32), nullable=False)
    verbosity: Mapped[str] = mapped_column(String(16), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "explanation_style IN ("
            "'examples_first', 'intuition_then_formula', 'formula_first'"
            ")",
            name="explanation_style",
        ),
        CheckConstraint(
            "verbosity IN ('short', 'normal', 'detailed')",
            name="verbosity",
        ),
    )


class McpServerConfig(TimestampMixin, Base):
    __tablename__ = "mcp_server_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mcp_key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    transport: Mapped[str] = mapped_column(String(32), default="stdio", nullable=False)
    command: Mapped[str | None] = mapped_column(String(500))
    url: Mapped[str | None] = mapped_column(String(1000))
    args: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    environment: Mapped[dict[str, str]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )
    headers: Mapped[dict[str, str]] = mapped_column(JSON, default=dict, nullable=False)
    secret_environment: Mapped[dict[str, str]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )
    secret_headers: Mapped[dict[str, str]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    agents: Mapped[list[Agent]] = relationship(
        secondary=agent_mcp_servers,
        back_populates="mcp_servers",
    )

    __table_args__ = (
        Index("ix_mcp_server_configs_enabled", "is_enabled"),
        Index("ix_mcp_server_configs_transport", "transport"),
    )


class SkillConfig(TimestampMixin, Base):
    __tablename__ = "skill_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    skill_key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    source_path: Mapped[str | None] = mapped_column(String(1000))
    instructions: Mapped[str | None] = mapped_column(Text)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    agents: Mapped[list[Agent]] = relationship(
        secondary=agent_skills,
        back_populates="skills",
    )

    __table_args__ = (
        Index("ix_skill_configs_enabled", "is_enabled"),
    )
