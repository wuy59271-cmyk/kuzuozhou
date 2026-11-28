"""Admin CRUD endpoints for skill configuration."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import SkillConfig
from permissions import CurrentUser, require_admin
from skill_schemas import SkillEnabledUpdate, SkillOut, SkillWrite

router = APIRouter(prefix="/api/v1/skills", tags=["skills"])


def to_out(item: SkillConfig) -> SkillOut:
    return SkillOut(
        id=item.id,
        skill_key=item.skill_key,
        display_name=item.display_name,
        description=item.description,
        source_path=item.source_path,
        instructions=item.instructions,
        config=item.config,
        is_enabled=item.is_enabled,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


async def get_or_404(db: AsyncSession, skill_key: str) -> SkillConfig:
    item = await db.scalar(
        select(SkillConfig).where(SkillConfig.skill_key == skill_key)
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Skill 不存在")
    return item


def apply_write(item: SkillConfig, body: SkillWrite) -> None:
    item.skill_key = body.skill_key
    item.display_name = body.display_name
    item.description = body.description
    item.source_path = body.source_path
    item.instructions = body.instructions
    item.config = body.config
    item.is_enabled = body.is_enabled


@router.get("", response_model=list[SkillOut])
async def list_skills(
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> list[SkillOut]:
    items = (
        await db.scalars(select(SkillConfig).order_by(SkillConfig.id))
    ).all()
    return [to_out(item) for item in items]


@router.get("/{skill_key}", response_model=SkillOut)
async def get_skill(
    skill_key: str,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> SkillOut:
    return to_out(await get_or_404(db, skill_key))


@router.post("", response_model=SkillOut, status_code=status.HTTP_201_CREATED)
async def create_skill(
    body: SkillWrite,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> SkillOut:
    item = SkillConfig()
    apply_write(item, body)
    db.add(item)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Skill 标识已存在") from exc
    await db.refresh(item)
    return to_out(item)


@router.put("/{skill_key}", response_model=SkillOut)
async def update_skill(
    skill_key: str,
    body: SkillWrite,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> SkillOut:
    item = await get_or_404(db, skill_key)
    apply_write(item, body)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Skill 标识已存在") from exc
    await db.refresh(item)
    return to_out(item)


@router.patch("/{skill_key}/enabled", response_model=SkillOut)
async def update_skill_enabled(
    skill_key: str,
    body: SkillEnabledUpdate,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> SkillOut:
    item = await get_or_404(db, skill_key)
    item.is_enabled = body.is_enabled
    await db.commit()
    await db.refresh(item)
    return to_out(item)


@router.delete("/{skill_key}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_skill(
    skill_key: str,
    _: CurrentUser = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Response:
    item = await get_or_404(db, skill_key)
    await db.delete(item)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
