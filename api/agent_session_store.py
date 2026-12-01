"""Persistent chat sessions, messages, and run lifecycle."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_providers.base import AgentHistoryMessage
from catalog import get_catalog_item
from database import SessionLocal
from learning_store import build_layer2_prompt
from models import Agent, AgentMessage, AgentRun, AgentSession
from progress_store import list_progress
from tutor_context import (
    assemble_tutor_prompt,
    load_core_spine,
    load_item_excerpt,
    render_layer1,
)

logger = logging.getLogger(__name__)

READING_STATUS_EMPTY = "尚无进度记录"
READING_STATUS_UNAVAILABLE = "读取失败，本次不能判断阅读进度"


class ChatSessionAccessError(RuntimeError):
    pass


class ReadingContextError(ValueError):
    pass


@dataclass(frozen=True)
class PreparedChat:
    session_id: str
    run_id: str
    history: list[AgentHistoryMessage]
    prompt_message: str


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _reading_status_line(*, status: str | None, lookup_failed: bool) -> str:
    """查询失败和确实没有记录必须用不同句子。"""
    if lookup_failed:
        return f"阅读状态：{READING_STATUS_UNAVAILABLE}"
    if status == "completed":
        return "阅读状态：已读完"
    if status == "started":
        return "阅读状态：阅读中"
    return f"阅读状态：{READING_STATUS_EMPTY}"


async def prepare_chat(
    db: AsyncSession,
    *,
    user_id: str,
    agent: Agent,
    message: str,
    session_id: str | None,
    item_id: str | None,
    selected_text: str | None,
) -> PreparedChat:
    if session_id:
        session = await db.scalar(
            select(AgentSession).where(
                AgentSession.id == session_id,
                AgentSession.user_id == user_id,
                AgentSession.agent_id == agent.id,
            )
        )
        if session is None:
            raise ChatSessionAccessError("会话不存在或无权访问")
    else:
        session = AgentSession(
            id=str(uuid4()),
            user_id=user_id,
            agent_id=agent.id,
            title="新对话",
            current_item_id=None,
        )
        db.add(session)
        await db.flush()

    item = None
    if item_id:
        item = get_catalog_item(item_id)
        if item is None:
            raise ReadingContextError("阅读材料不存在")

    previous = list(
        (
            await db.scalars(
                select(AgentMessage)
                .where(AgentMessage.session_id == session.id)
                .order_by(AgentMessage.id.desc())
                .limit(100)
            )
        ).all()
    )
    previous.reverse()
    history = [
        AgentHistoryMessage(
            role=row.role,
            content=row.content,
        )
        for row in previous
        if row.role in {"user", "assistant"}
    ]

    progress_status = None
    progress_lookup_failed = False
    if item_id:
        try:
            progress = await list_progress(user_id)
            progress_status = next(
                (
                    row.get("status")
                    for row in progress
                    if row.get("item_id") == item_id
                ),
                None,
            )
        except Exception as exc:
            logger.warning(
                "阅读进度查询失败，不把它写成空记录: %s",
                type(exc).__name__,
            )
            progress_lookup_failed = True

    context_lines: list[str] = []
    if item is not None:
        context_lines.append(f"当前阅读材料：{item.get('title', item_id)}")
        context_lines.append(
            _reading_status_line(
                status=progress_status,
                lookup_failed=progress_lookup_failed,
            )
        )
    if selected_text and selected_text.strip():
        context_lines.append("用户选中文本：\n" + selected_text.strip())
    layer1 = render_layer1(
        spine=load_core_spine(),
        excerpt=load_item_excerpt(item_id) if item_id else None,
    )
    layer2 = await build_layer2_prompt(
        db,
        user_id=user_id,
        item_id=item_id,
        has_history=bool(history),
    )
    prompt_message = assemble_tutor_prompt(
        layer1=layer1,
        layer2=layer2,
        reading_lines=context_lines,
        user_message=message,
    )

    if session.title == "新对话":
        session.title = message.strip()[:40] or "新对话"
    if item_id:
        session.current_item_id = item_id
    session.updated_at = _now()

    run = AgentRun(
        id=str(uuid4()),
        session_id=session.id,
        agent_id=agent.id,
        user_id=user_id,
        status="running",
        model_name=(
            agent.agentscope_config.model_name
            if agent.agentscope_config is not None
            else None
        ),
    )
    db.add(run)
    db.add(
        AgentMessage(
            session_id=session.id,
            run_id=run.id,
            role="user",
            content=message,
        )
    )
    await db.commit()
    return PreparedChat(
        session_id=session.id,
        run_id=run.id,
        history=history,
        prompt_message=prompt_message,
    )


async def complete_run(
    *,
    run_id: str,
    session_id: str,
    content: str,
    reply_id: str | None,
) -> None:
    async with SessionLocal() as db:
        run = await db.get(AgentRun, run_id)
        if run is None:
            return
        run.status = "completed"
        run.finished_at = _now()
        run.error = None
        if content:
            db.add(
                AgentMessage(
                    session_id=session_id,
                    run_id=run_id,
                    role="assistant",
                    content=content,
                    reply_id=reply_id,
                )
            )
        session = await db.get(AgentSession, session_id)
        if session is not None:
            session.updated_at = _now()
        await db.commit()


async def fail_run(
    *,
    run_id: str,
    status: str,
    error: str,
) -> None:
    async with SessionLocal() as db:
        run = await db.get(AgentRun, run_id)
        if run is None:
            return
        run.status = status
        run.error = error[:2000]
        run.finished_at = _now()
        await db.commit()


async def list_sessions(
    db: AsyncSession,
    *,
    user_id: str,
    agent_id: int,
) -> list[AgentSession]:
    return list(
        (
            await db.scalars(
                select(AgentSession)
                .where(
                    AgentSession.user_id == user_id,
                    AgentSession.agent_id == agent_id,
                )
                .order_by(AgentSession.updated_at.desc())
                .limit(50)
            )
        ).all()
    )


async def get_session_messages(
    db: AsyncSession,
    *,
    user_id: str,
    session_id: str,
) -> tuple[AgentSession, list[AgentMessage]]:
    session = await db.scalar(
        select(AgentSession).where(
            AgentSession.id == session_id,
            AgentSession.user_id == user_id,
        )
    )
    if session is None:
        raise ChatSessionAccessError("会话不存在或无权访问")
    messages = list(
        (
            await db.scalars(
                select(AgentMessage)
                .where(AgentMessage.session_id == session_id)
                .order_by(AgentMessage.id)
            )
        ).all()
    )
    return session, messages
