"""Admin CRUD endpoints for MCP server configuration."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from mcp_schemas import (
    McpServerEnabledUpdate,
    McpServerOut,
    McpServerWrite,
)
from models import McpServerConfig
from permissions import CurrentUser, require_admin

router = APIRouter(prefix="/api/v1/mcp-servers", tags=["mcp-servers"])


def to_out(item: McpServerConfig) -> McpServerOut:
    return McpServerOut(
        id=item.id,
        mcp_key=item.mcp_key,
        display_name=item.display_name,
        description=item.description,
        transport=item.transport,
        command=item.command,
        url=item.url,
        args=item.args,
        environment=item.environment,
        headers=item.headers,
        secret_environment_keys=sorted(item.secret_environment),
        secret_header_keys=sorted(item.secret_headers),
        config=item.config,
        is_enabled=item.is_enabled,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


async def get_or_404(db: AsyncSession, mcp_key: str) -> McpServerConfig:
    item = await db.scalar(
        select(McpServerConfig).where(McpServerConfig.mcp_key == mcp_key)
    )
    if item is None:
        raise HTTPException(status_code=404, detail="MCP 服务不存在")
    return item


def apply_write(item: McpServerConfig, body: McpServerWrite) -> None:
    item.mcp_key = body.mcp_key
    item.display_name = body.display_name
    item.description = body.description
    item.transport = body.transport
    item.command = body.command
    item.url = str(body.url) if body.url is not None else None
    item.args = body.args
    item.environment = body.environment
    item.headers = body.headers
    if body.secret_environment is not None:
        item.secret_environment = body.secret_environment
    if body.secret_headers is not None:
        item.secret_headers = body.secret_headers
    item.config = body.config
    item.is_enabled = body.is_enabled


def validate_merged_secret_keys(
    item: McpServerConfig,
    body: McpServerWrite,
) -> None:
    secret_environment = (
        body.secret_environment
        if body.secret_environment is not None
        else item.secret_environment
    )
    secret_headers = (
        body.secret_headers
        if body.secret_headers is not None
        else item.secret_headers
    )
    if set(body.environment) & set(secret_environment):
        raise HTTPException(
            status_code=422,
            detail="environment 与已有 secret_environment 的 key 不能重复",
        )
    if set(body.headers) & set(secret_headers):
        raise HTTPException(
            status_code=422,
            detail="headers 与已有 secret_headers 的 key 不能重复",
        )


@router.get("", response_model=list[McpServerOut])
async def list_mcp_servers(
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> list[McpServerOut]:
    items = (
        await db.scalars(select(McpServerConfig).order_by(McpServerConfig.id))
    ).all()
    return [to_out(item) for item in items]


@router.get("/{mcp_key}", response_model=McpServerOut)
async def get_mcp_server(
    mcp_key: str,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> McpServerOut:
    return to_out(await get_or_404(db, mcp_key))


@router.post("", response_model=McpServerOut, status_code=status.HTTP_201_CREATED)
async def create_mcp_server(
    body: McpServerWrite,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> McpServerOut:
    item = McpServerConfig(secret_environment={}, secret_headers={})
    validate_merged_secret_keys(item, body)
    apply_write(item, body)
    db.add(item)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="MCP 标识已存在") from exc
    await db.refresh(item)
    return to_out(item)


@router.put("/{mcp_key}", response_model=McpServerOut)
async def update_mcp_server(
    mcp_key: str,
    body: McpServerWrite,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> McpServerOut:
    item = await get_or_404(db, mcp_key)
    validate_merged_secret_keys(item, body)
    apply_write(item, body)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="MCP 标识已存在") from exc
    await db.refresh(item)
    return to_out(item)


@router.patch("/{mcp_key}/enabled", response_model=McpServerOut)
async def update_mcp_server_enabled(
    mcp_key: str,
    body: McpServerEnabledUpdate,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> McpServerOut:
    item = await get_or_404(db, mcp_key)
    item.is_enabled = body.is_enabled
    await db.commit()
    await db.refresh(item)
    return to_out(item)


@router.delete("/{mcp_key}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_mcp_server(
    mcp_key: str,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Response:
    item = await get_or_404(db, mcp_key)
    await db.delete(item)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
