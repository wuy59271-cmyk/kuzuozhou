"""One-turn chat endpoint backed by the selected agent provider."""

from __future__ import annotations

import logging
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from agent_chat_service import AgentChatService, get_agent_chat_service
from agent_providers.base import (
    AgentModelConfigurationError,
    AgentProviderConfigError,
    AgentRuntime,
    AgentRuntimeNotSupportedError,
)
from database import get_db
from models import Agent
from permissions import CurrentUser, get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/agents", tags=["agent-chat"])


class AgentChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=20000)


class AgentChatResponse(BaseModel):
    agent_key: str
    reply_id: str | None
    text: str


def _agent_query():
    return select(Agent).options(
        selectinload(Agent.agentscope_config),
        selectinload(Agent.external_config),
    )


def _map_runtime_error(exc: Exception) -> HTTPException:
    if isinstance(exc, AgentModelConfigurationError):
        return HTTPException(status_code=503, detail=str(exc))
    if isinstance(exc, AgentProviderConfigError):
        return HTTPException(status_code=422, detail=str(exc))
    if isinstance(exc, AgentRuntimeNotSupportedError):
        return HTTPException(status_code=409, detail=str(exc))
    logger.error(
        "Agent runtime setup failed: error=%s",
        type(exc).__name__,
    )
    return HTTPException(status_code=502, detail="模型调用失败，请稍后重试")


@router.post("/{agent_key}/chat", response_model=AgentChatResponse)
async def chat_with_agent(
    agent_key: str,
    body: AgentChatRequest,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    service: AgentChatService = Depends(get_agent_chat_service),
) -> AgentChatResponse:
    del user
    agent = await db.scalar(
        _agent_query().where(Agent.agent_key == agent_key)
    )
    if agent is None:
        raise HTTPException(status_code=404, detail="智能体不存在")
    if not agent.is_enabled:
        raise HTTPException(status_code=409, detail="智能体已停用")

    try:
        result = await service.chat(agent, body.message)
    except (
        AgentModelConfigurationError,
        AgentProviderConfigError,
        AgentRuntimeNotSupportedError,
    ) as exc:
        raise _map_runtime_error(exc) from exc
    except Exception as exc:
        logger.error(
            "Agent chat failed: agent=%s error=%s",
            agent_key,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=502,
            detail="模型调用失败，请稍后重试",
        ) from exc

    return AgentChatResponse(
        agent_key=agent.agent_key,
        reply_id=result.reply_id,
        text=result.text,
    )


@router.post("/{agent_key}/chat/stream")
async def stream_chat_with_agent(
    agent_key: str,
    body: AgentChatRequest,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    service: AgentChatService = Depends(get_agent_chat_service),
) -> StreamingResponse:
    del user
    agent = await db.scalar(
        _agent_query().where(Agent.agent_key == agent_key)
    )
    if agent is None:
        raise HTTPException(status_code=404, detail="智能体不存在")
    if not agent.is_enabled:
        raise HTTPException(status_code=409, detail="智能体已停用")

    try:
        runtime: AgentRuntime = await service.open_runtime(agent)
    except (
        AgentModelConfigurationError,
        AgentProviderConfigError,
        AgentRuntimeNotSupportedError,
    ) as exc:
        raise _map_runtime_error(exc) from exc

    async def event_stream():
        try:
            async for event in runtime.reply_stream(body.message):
                data = json.dumps(event.data, ensure_ascii=False)
                yield f"event: {event.event_type}\ndata: {data}\n\n"
        except Exception as exc:
            logger.error(
                "Agent stream failed: agent=%s error=%s",
                agent_key,
                type(exc).__name__,
            )
            data = json.dumps(
                {"message": "模型调用失败，请稍后重试"},
                ensure_ascii=False,
            )
            yield f"event: error\ndata: {data}\n\n"
        finally:
            try:
                await runtime.close()
            except Exception:
                logger.exception(
                    "Agent stream close failed: agent=%s",
                    agent_key,
                )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
