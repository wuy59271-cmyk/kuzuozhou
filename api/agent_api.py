"""CRUD endpoints for registered agents."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from agent_schemas import (
    AgentEnabledUpdate,
    AgentOut,
    AgentWrite,
    AgentscopeConfigOut,
    ExternalAgentConfigOut,
)
from database import get_db
from models import Agent, AgentscopeAgentConfig, ExternalAgentConfig
from permissions import CurrentUser, UserRole, get_current_user, require_admin

router = APIRouter(prefix="/api/v1/agents", tags=["agents"])


def _agent_query():
    return select(Agent).options(
        selectinload(Agent.agentscope_config),
        selectinload(Agent.external_config),
    )


def _to_out(agent: Agent, *, include_runtime: bool) -> AgentOut:
    agentscope_config = None
    external_config = None
    if include_runtime and agent.agentscope_config is not None:
        config = agent.agentscope_config
        agentscope_config = AgentscopeConfigOut(
            model_provider=config.model_provider,
            model_name=config.model_name,
            system_prompt=config.system_prompt,
            runtime_config=config.runtime_config,
        )
    if include_runtime and agent.external_config is not None:
        config = agent.external_config
        external_config = ExternalAgentConfigOut(
            protocol=config.protocol,
            endpoint=config.endpoint,
            agent_card_url=config.agent_card_url,
            auth_type=config.auth_type,
            auth_ref=config.auth_ref,
            timeout_seconds=config.timeout_seconds,
            runtime_config=config.runtime_config,
        )
    return AgentOut(
        id=agent.id,
        agent_key=agent.agent_key,
        display_name=agent.display_name,
        description=agent.description,
        agent_type=agent.agent_type,
        capabilities=agent.capabilities,
        metadata=agent.extra_metadata,
        version=agent.version,
        is_enabled=agent.is_enabled,
        created_at=agent.created_at,
        updated_at=agent.updated_at,
        agentscope_config=agentscope_config,
        external_config=external_config,
    )


async def _get_agent_or_404(
    db: AsyncSession,
    agent_key: str,
    *,
    include_runtime: bool = True,
) -> Agent:
    agent = await db.scalar(_agent_query().where(Agent.agent_key == agent_key))
    if agent is None:
        raise HTTPException(status_code=404, detail="智能体不存在")
    if not include_runtime:
        agent.agentscope_config = None
        agent.external_config = None
    return agent


def _apply_common(agent: Agent, body: AgentWrite) -> None:
    agent.agent_key = body.agent_key
    agent.display_name = body.display_name
    agent.description = body.description
    agent.agent_type = body.agent_type
    agent.capabilities = body.capabilities
    agent.extra_metadata = body.metadata
    agent.is_enabled = body.is_enabled


def _new_agentscope_config(body: AgentWrite) -> AgentscopeAgentConfig:
    assert body.agentscope_config is not None
    config = body.agentscope_config
    return AgentscopeAgentConfig(
        model_provider=config.model_provider,
        model_name=config.model_name,
        system_prompt=config.system_prompt,
        runtime_config=config.runtime_config,
    )


def _new_external_config(body: AgentWrite) -> ExternalAgentConfig:
    assert body.external_config is not None
    config = body.external_config
    return ExternalAgentConfig(
        protocol=config.protocol,
        endpoint=str(config.endpoint) if config.endpoint is not None else None,
        agent_card_url=(
            str(config.agent_card_url)
            if config.agent_card_url is not None
            else None
        ),
        auth_type=config.auth_type,
        auth_ref=config.auth_ref,
        timeout_seconds=config.timeout_seconds,
        runtime_config=config.runtime_config,
    )


async def _replace_runtime_config(
    db: AsyncSession,
    agent: Agent,
    body: AgentWrite,
) -> None:
    if agent.agent_type == body.agent_type:
        if body.agent_type == "agentscope":
            assert body.agentscope_config is not None
            config = body.agentscope_config
            if agent.agentscope_config is None:
                agent.agentscope_config = _new_agentscope_config(body)
            else:
                agent.agentscope_config.model_provider = config.model_provider
                agent.agentscope_config.model_name = config.model_name
                agent.agentscope_config.system_prompt = config.system_prompt
                agent.agentscope_config.runtime_config = config.runtime_config
            return

        assert body.external_config is not None
        config = body.external_config
        if agent.external_config is None:
            agent.external_config = _new_external_config(body)
        else:
            agent.external_config.protocol = config.protocol
            agent.external_config.endpoint = (
                str(config.endpoint) if config.endpoint is not None else None
            )
            agent.external_config.agent_card_url = (
                str(config.agent_card_url)
                if config.agent_card_url is not None
                else None
            )
            agent.external_config.auth_type = config.auth_type
            agent.external_config.auth_ref = config.auth_ref
            agent.external_config.timeout_seconds = config.timeout_seconds
            agent.external_config.runtime_config = config.runtime_config
        return

    old_agentscope = agent.agentscope_config
    old_external = agent.external_config
    agent.agentscope_config = None
    agent.external_config = None
    if old_agentscope is not None:
        await db.delete(old_agentscope)
    if old_external is not None:
        await db.delete(old_external)
    await db.flush()

    if body.agent_type == "agentscope":
        agent.agentscope_config = _new_agentscope_config(body)
    else:
        agent.external_config = _new_external_config(body)


@router.get("", response_model=list[AgentOut])
async def list_agents(
    include_disabled: bool = Query(default=False),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[AgentOut]:
    if include_disabled and user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="仅管理员可以查看停用智能体")
    stmt = _agent_query().order_by(Agent.id)
    if user.role != UserRole.ADMIN or not include_disabled:
        stmt = stmt.where(Agent.is_enabled.is_(True))
    agents = (await db.scalars(stmt)).all()
    return [_to_out(agent, include_runtime=user.role == UserRole.ADMIN) for agent in agents]


@router.get("/{agent_key}", response_model=AgentOut)
async def get_agent(
    agent_key: str,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AgentOut:
    agent = await _get_agent_or_404(db, agent_key)
    if user.role != UserRole.ADMIN and not agent.is_enabled:
        raise HTTPException(status_code=404, detail="智能体不存在")
    return _to_out(agent, include_runtime=user.role == UserRole.ADMIN)


@router.post("", response_model=AgentOut, status_code=status.HTTP_201_CREATED)
async def create_agent(
    body: AgentWrite,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> AgentOut:
    agent = Agent()
    _apply_common(agent, body)
    if body.agent_type == "agentscope":
        agent.agentscope_config = _new_agentscope_config(body)
    else:
        agent.external_config = _new_external_config(body)
    db.add(agent)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="智能体标识已存在") from exc
    await db.refresh(agent)
    return _to_out(agent, include_runtime=True)


@router.put("/{agent_key}", response_model=AgentOut)
async def update_agent(
    agent_key: str,
    body: AgentWrite,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> AgentOut:
    agent = await _get_agent_or_404(db, agent_key)
    await _replace_runtime_config(db, agent, body)
    agent.agent_key = body.agent_key
    agent.display_name = body.display_name
    agent.description = body.description
    agent.agent_type = body.agent_type
    agent.capabilities = body.capabilities
    agent.extra_metadata = body.metadata
    agent.is_enabled = body.is_enabled
    agent.version += 1
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="智能体标识已存在") from exc
    await db.refresh(agent)
    return _to_out(agent, include_runtime=True)


@router.patch("/{agent_key}/enabled", response_model=AgentOut)
async def update_agent_enabled(
    agent_key: str,
    body: AgentEnabledUpdate,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> AgentOut:
    agent = await _get_agent_or_404(db, agent_key)
    agent.is_enabled = body.is_enabled
    agent.version += 1
    await db.commit()
    await db.refresh(agent)
    return _to_out(agent, include_runtime=True)


@router.delete("/{agent_key}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agent(
    agent_key: str,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Response:
    agent = await _get_agent_or_404(db, agent_key)
    await db.delete(agent)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
