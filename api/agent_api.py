"""CRUD endpoints for registered agents."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from agent_providers import get_agent_provider_registry
from agent_providers.base import (
    AgentProviderConfigError,
    AgentProviderDescriptor,
    ProviderConfigBundle,
)
from agent_schemas import (
    AgentEnabledUpdate,
    AgentOut,
    AgentWrite,
    AgentscopeConfigOut,
    ExternalAgentConfigOut,
)
from database import get_db
from models import Agent
from permissions import CurrentUser, UserRole, get_current_user, require_admin

router = APIRouter(prefix="/api/v1/agents", tags=["agents"])
provider_registry = get_agent_provider_registry()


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
) -> Agent:
    agent = await db.scalar(_agent_query().where(Agent.agent_key == agent_key))
    if agent is None:
        raise HTTPException(status_code=404, detail="智能体不存在")
    return agent


def _apply_common(agent: Agent, body: AgentWrite) -> None:
    agent.agent_key = body.agent_key
    agent.display_name = body.display_name
    agent.description = body.description
    agent.agent_type = body.agent_type
    agent.capabilities = body.capabilities
    agent.extra_metadata = body.metadata
    agent.is_enabled = body.is_enabled


def _prepare_config(body: AgentWrite) -> ProviderConfigBundle:
    try:
        provider = provider_registry.validate(body)
        return provider.build_config(body)
    except AgentProviderConfigError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


async def _replace_runtime_config(
    db: AsyncSession,
    agent: Agent,
    config_bundle: ProviderConfigBundle,
) -> None:
    old_agentscope = agent.agentscope_config
    old_external = agent.external_config
    agent.agentscope_config = None
    agent.external_config = None
    if old_agentscope is not None:
        await db.delete(old_agentscope)
    if old_external is not None:
        await db.delete(old_external)
    await db.flush()

    agent.agentscope_config = config_bundle.agentscope_config
    agent.external_config = config_bundle.external_config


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


@router.get(
    "/providers",
    response_model=list[AgentProviderDescriptor],
)
async def list_agent_providers(
    _: CurrentUser = Depends(require_admin),
) -> list[AgentProviderDescriptor]:
    return provider_registry.descriptors()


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
    config_bundle = _prepare_config(body)
    agent = Agent()
    _apply_common(agent, body)
    agent.agentscope_config = config_bundle.agentscope_config
    agent.external_config = config_bundle.external_config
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
    config_bundle = _prepare_config(body)
    agent = await _get_agent_or_404(db, agent_key)
    await _replace_runtime_config(db, agent, config_bundle)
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
