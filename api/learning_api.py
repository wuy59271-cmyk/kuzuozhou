"""当前用户的学习记录 API。user_id 只来自登录态。"""

from __future__ import annotations

import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from auth import get_current_user_id
from learning_store import (
    LearningPersistError,
    LearningValidationError,
    create_stuck_point,
    get_preference,
    get_quiz_attempt,
    lesson_summary,
    list_concepts,
    list_quiz_attempts,
    list_stuck_points,
    save_concepts,
    save_preference,
    submit_quiz,
    update_stuck_point,
)
from models import (
    LearnerConcept,
    LearnerStuckPoint,
    QuizAttempt,
    TeachingPreference,
)

router = APIRouter(prefix="/api/v1/learning", tags=["learning"])

ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,99}$"


class QuizAnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(pattern=ID_PATTERN)
    answer: str = Field(max_length=5000)
    is_correct: bool


class ConceptIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    concept_id: str = Field(pattern=ID_PATTERN)
    status: Literal["not_covered", "covered", "needs_review"]
    item_id: str | None = Field(default=None, pattern=ID_PATTERN)


class QuizSubmitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: str = Field(pattern=ID_PATTERN)
    quiz_id: str = Field(pattern=ID_PATTERN)
    answers: list[QuizAnswerIn] = Field(min_length=1, max_length=100)
    concepts: list[ConceptIn] = Field(default_factory=list, max_length=50)


class ConceptUpsertIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    concepts: list[ConceptIn] = Field(min_length=1, max_length=50)


class StuckCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1, max_length=200)
    item_id: str | None = Field(default=None, pattern=ID_PATTERN)
    concept_id: str | None = Field(default=None, pattern=ID_PATTERN)


class StuckUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["open", "resolved"]
    summary: str | None = Field(default=None, min_length=1, max_length=200)


class PreferenceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    explanation_style: Literal[
        "examples_first",
        "intuition_then_formula",
        "formula_first",
    ]
    verbosity: Literal["short", "normal", "detailed"]
    note: str | None = Field(default=None, max_length=500)


def _raise_store_error(exc: LearningPersistError | LearningValidationError) -> None:
    if isinstance(exc, LearningValidationError):
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    raise HTTPException(
        status_code=503,
        detail={"code": exc.code, "message": exc.message},
    ) from exc


def _attempt_payload(row: QuizAttempt) -> dict:
    answers = list(row.answers)
    return {
        "persisted": True,
        "attempt_id": row.attempt_id,
        "user_id": row.user_id,
        "item_id": row.item_id,
        "quiz_id": row.quiz_id,
        "score": row.score,
        "question_count": len(answers),
        "submitted_at": row.submitted_at,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
        "answers": [
            {
                "question_id": answer.question_id,
                "answer": answer.answer,
                "is_correct": answer.is_correct,
                "created_at": answer.created_at,
                "updated_at": answer.updated_at,
            }
            for answer in answers
        ],
    }


def _concept_payload(row: LearnerConcept) -> dict:
    return {
        "user_id": row.user_id,
        "concept_id": row.concept_id,
        "item_id": row.item_id,
        "status": row.status,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def _stuck_payload(row: LearnerStuckPoint) -> dict:
    return {
        "persisted": True,
        "stuck_id": row.stuck_id,
        "user_id": row.user_id,
        "summary": row.summary,
        "status": row.status,
        "item_id": row.item_id,
        "concept_id": row.concept_id,
        "resolved_at": row.resolved_at,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def _preference_payload(row: TeachingPreference) -> dict:
    return {
        "persisted": True,
        "user_id": row.user_id,
        "explanation_style": row.explanation_style,
        "verbosity": row.verbosity,
        "note": row.note,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


@router.post("/quiz-attempts", status_code=201)
async def post_quiz_attempt(
    body: QuizSubmitIn,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> dict:
    try:
        row = await submit_quiz(
            db,
            user_id=user_id,
            item_id=body.item_id,
            quiz_id=body.quiz_id,
            answers=[item.model_dump() for item in body.answers],
            concepts=[item.model_dump() for item in body.concepts],
        )
    except (LearningPersistError, LearningValidationError) as exc:
        _raise_store_error(exc)
    return _attempt_payload(row)


@router.get("/quiz-attempts")
async def get_quiz_attempts(
    item_id: str = Query(pattern=ID_PATTERN),
    quiz_id: str | None = Query(default=None, pattern=ID_PATTERN),
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = await list_quiz_attempts(
        db,
        user_id=user_id,
        item_id=item_id,
        quiz_id=quiz_id,
    )
    return {"items": [_attempt_payload(row) for row in rows]}


@router.get("/quiz-attempts/{attempt_id}")
async def get_one_quiz_attempt(
    attempt_id: str,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> dict:
    row = await get_quiz_attempt(db, user_id=user_id, attempt_id=attempt_id)
    if row is None:
        raise HTTPException(status_code=404, detail="答卷不存在")
    return _attempt_payload(row)


@router.put("/concepts")
async def put_concepts(
    body: ConceptUpsertIn,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> dict:
    try:
        rows = await save_concepts(
            db,
            user_id=user_id,
            concepts=[item.model_dump() for item in body.concepts],
        )
    except (LearningPersistError, LearningValidationError) as exc:
        _raise_store_error(exc)
    return {"persisted": True, "items": [_concept_payload(row) for row in rows]}


@router.get("/concepts")
async def get_concepts(
    item_id: str | None = Query(default=None, pattern=ID_PATTERN),
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = await list_concepts(db, user_id=user_id, item_id=item_id)
    return {"items": [_concept_payload(row) for row in rows]}


@router.post("/stuck-points", status_code=201)
async def post_stuck_point(
    body: StuckCreateIn,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> dict:
    try:
        row = await create_stuck_point(
            db,
            user_id=user_id,
            summary=body.summary,
            item_id=body.item_id,
            concept_id=body.concept_id,
        )
    except LearningPersistError as exc:
        _raise_store_error(exc)
    return _stuck_payload(row)


@router.put("/stuck-points/{stuck_id}")
async def put_stuck_point(
    stuck_id: str,
    body: StuckUpdateIn,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> dict:
    try:
        row = await update_stuck_point(
            db,
            user_id=user_id,
            stuck_id=stuck_id,
            status=body.status,
            summary=body.summary,
        )
    except LearningPersistError as exc:
        _raise_store_error(exc)
    if row is None:
        raise HTTPException(status_code=404, detail="卡点不存在")
    return _stuck_payload(row)


@router.get("/stuck-points")
async def get_stuck_points(
    item_id: str | None = Query(default=None, pattern=ID_PATTERN),
    status: Literal["open", "resolved"] | None = None,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows = await list_stuck_points(
        db,
        user_id=user_id,
        item_id=item_id,
        status=status,
    )
    return {"items": [_stuck_payload(row) for row in rows]}


@router.get("/preferences")
async def get_teaching_preference(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> dict:
    row = await get_preference(db, user_id=user_id)
    return {"preference": None if row is None else _preference_payload(row)}


@router.put("/preferences")
async def put_teaching_preference(
    body: PreferenceIn,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> dict:
    try:
        row = await save_preference(
            db,
            user_id=user_id,
            explanation_style=body.explanation_style,
            verbosity=body.verbosity,
            note=body.note,
        )
    except (LearningPersistError, LearningValidationError) as exc:
        _raise_store_error(exc)
    return {"preference": _preference_payload(row)}


@router.get("/lessons/{item_id}/summary")
async def get_lesson_summary(
    item_id: str,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if re.fullmatch(ID_PATTERN, item_id) is None:
        raise HTTPException(status_code=422, detail="item_id 无效")
    summary = await lesson_summary(db, user_id=user_id, item_id=item_id)
    return summary
