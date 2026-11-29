"""Chat and session endpoints backed by the selected agent provider."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from agent_chat_service import AgentChatService, get_agent_chat_service
from agent_providers.base import (
    AgentModelConfigurationError,
    AgentProviderConfigError,
    AgentRuntimeNotSupportedError,
)
from agent_session_store import (
    ChatSessionAccessError,
    ReadingContextError,
    complete_run,
    fail_run,
    get_session_messages,
    list_sessions,
    prepare_chat,
)
from database import SessionLocal, get_db
from models import Agent, AgentSession
from permissions import CurrentUser, get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/agents", tags=["agent-chat"])
session_router = APIRouter(
    prefix="/api/v1/agent-sessions",
    tags=["agent-sessions"],
)


class ReadingContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: str | None = Field(default=None, max_length=100)
    selected_text: str | None = Field(default=None, max_length=5000)


class AgentChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=20000)
    session_id: str | None = Field(default=None, max_length=36)
    reading_context: ReadingContext | None = None


class AgentChatResponse(BaseModel):
    session_id: str
    run_id: str
    agent_key: str
    reply_id: str | None
    text: str


class AgentSessionOut(BaseModel):
    id: str
    title: str
    current_item_id: str | None
    created_at: datetime
    updated_at: datetime


class AgentMessageOut(BaseModel):
    id: int
    run_id: str | None
    role: str
    content: str
    reply_id: str | None
    created_at: datetime


class AgentSessionMessagesOut(BaseModel):
    session: AgentSessionOut
    messages: list[AgentMessageOut]


def _agent_query():
    return select(Agent).options(
        selectinload(Agent.agentscope_config),
        selectinload(Agent.external_config),
    )


async def _load_agent(agent_key: str) -> Agent:
    async with SessionLocal() as db:
        agent = await db.scalar(
            _agent_query().where(Agent.agent_key == agent_key)
        )
        if agent is None:
            raise HTTPException(status_code=404, detail="智能体不存在")
        if not agent.is_enabled:
            raise HTTPException(status_code=409, detail="智能体已停用")
        return agent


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


async def _prepare(
    *,
    user_id: str,
    agent: Agent,
    body: AgentChatRequest,
):
    async with SessionLocal() as db:
        try:
            return await prepare_chat(
                db,
                user_id=user_id,
                agent=agent,
                message=body.message,
                session_id=body.session_id,
                item_id=body.reading_context.item_id
                if body.reading_context is not None
                else None,
                selected_text=body.reading_context.selected_text
                if body.reading_context is not None
                else None,
            )
        except ChatSessionAccessError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ReadingContextError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/{agent_key}/chat", response_model=AgentChatResponse)
async def chat_with_agent(
    agent_key: str,
    body: AgentChatRequest,
    user: CurrentUser = Depends(get_current_user),
    service: AgentChatService = Depends(get_agent_chat_service),
) -> AgentChatResponse:
    agent = await _load_agent(agent_key)
    prepared = await _prepare(
        user_id=user.user_id,
        agent=agent,
        body=body,
    )
    try:
        result = await service.chat(
            agent,
            prepared.prompt_message,
            user_id=user.user_id,
            session_id=prepared.session_id,
            history=prepared.history,
        )
    except (
        AgentModelConfigurationError,
        AgentProviderConfigError,
        AgentRuntimeNotSupportedError,
    ) as exc:
        await fail_run(
            run_id=prepared.run_id,
            status="failed",
            error=str(exc),
        )
        raise _map_runtime_error(exc) from exc
    except Exception as exc:
        await fail_run(
            run_id=prepared.run_id,
            status="failed",
            error=type(exc).__name__,
        )
        logger.error(
            "Agent chat failed: agent=%s error=%s",
            agent_key,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=502,
            detail="模型调用失败，请稍后重试",
        ) from exc

    await complete_run(
        run_id=prepared.run_id,
        session_id=prepared.session_id,
        content=result.text,
        reply_id=result.reply_id,
    )
    return AgentChatResponse(
        session_id=prepared.session_id,
        run_id=prepared.run_id,
        agent_key=agent.agent_key,
        reply_id=result.reply_id,
        text=result.text,
    )


@router.post("/{agent_key}/chat/stream")
async def stream_chat_with_agent(
    agent_key: str,
    body: AgentChatRequest,
    user: CurrentUser = Depends(get_current_user),
    service: AgentChatService = Depends(get_agent_chat_service),
) -> StreamingResponse:
    agent = await _load_agent(agent_key)
    prepared = await _prepare(
        user_id=user.user_id,
        agent=agent,
        body=body,
    )
    try:
        runtime = await service.prepare_runtime(
            agent,
            user_id=user.user_id,
            session_id=prepared.session_id,
            history=prepared.history,
        )
    except (
        AgentModelConfigurationError,
        AgentProviderConfigError,
        AgentRuntimeNotSupportedError,
    ) as exc:
        await fail_run(
            run_id=prepared.run_id,
            status="failed",
            error=str(exc),
        )
        raise _map_runtime_error(exc) from exc
    except Exception as exc:
        await fail_run(
            run_id=prepared.run_id,
            status="failed",
            error=type(exc).__name__,
        )
        logger.error(
            "Agent stream runtime prepare failed: agent=%s error=%s",
            agent_key,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=502,
            detail="模型调用失败，请稍后重试",
        ) from exc

    async def event_stream():
        reply_text = ""
        reply_id: str | None = None
        run_status = "failed"
        yield (
            "event: session\n"
            "data: "
            + json.dumps(
                {
                    "session_id": prepared.session_id,
                    "run_id": prepared.run_id,
                },
                ensure_ascii=False,
            )
            + "\n\n"
        )
        try:
            async with service.session_guard(
                agent,
                user_id=user.user_id,
                session_id=prepared.session_id,
            ):
                async for event in runtime.reply_stream(
                    prepared.prompt_message
                ):
                    if event.event_type == "text_delta":
                        reply_text += str(event.data.get("delta", ""))
                    elif event.event_type in {"start", "done"}:
                        reply_id = str(
                            event.data.get("reply_id") or reply_id or ""
                        ) or None
                    if event.event_type == "done":
                        run_status = "completed"
                    data = json.dumps(event.data, ensure_ascii=False)
                    yield f"event: {event.event_type}\ndata: {data}\n\n"
            if run_status == "completed":
                await complete_run(
                    run_id=prepared.run_id,
                    session_id=prepared.session_id,
                    content=reply_text,
                    reply_id=reply_id,
                )
            else:
                await fail_run(
                    run_id=prepared.run_id,
                    status="failed",
                    error="模型回复未正常结束",
                )
        except asyncio.CancelledError:
            await fail_run(
                run_id=prepared.run_id,
                status="interrupted",
                error="客户端断开连接",
            )
            raise
        except Exception as exc:
            await fail_run(
                run_id=prepared.run_id,
                status="failed",
                error=type(exc).__name__,
            )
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

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


def _session_out(session: AgentSession) -> AgentSessionOut:
    return AgentSessionOut(
        id=session.id,
        title=session.title,
        current_item_id=session.current_item_id,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


@session_router.get("", response_model=list[AgentSessionOut])
async def list_agent_sessions(
    agent_key: str = Query(min_length=1),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[AgentSessionOut]:
    agent = await db.scalar(
        select(Agent).where(Agent.agent_key == agent_key)
    )
    if agent is None:
        raise HTTPException(status_code=404, detail="智能体不存在")
    sessions = await list_sessions(
        db,
        user_id=user.user_id,
        agent_id=agent.id,
    )
    return [_session_out(item) for item in sessions]


@session_router.get(
    "/{session_id}/messages",
    response_model=AgentSessionMessagesOut,
)
async def get_agent_session_messages(
    session_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AgentSessionMessagesOut:
    try:
        session, messages = await get_session_messages(
            db,
            user_id=user.user_id,
            session_id=session_id,
        )
    except ChatSessionAccessError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return AgentSessionMessagesOut(
        session=_session_out(session),
        messages=[
            AgentMessageOut(
                id=item.id,
                run_id=item.run_id,
                role=item.role,
                content=item.content,
                reply_id=item.reply_id,
                created_at=item.created_at,
            )
            for item in messages
        ],
    )
