"""学习记录读写与第二层提示词。

身份来自 Supabase Auth。课级 started/completed 仍在 Supabase user_progress。
测验、知识点、卡点和讲解偏好在业务库，由本模块读写。
不把这些记录写进静态教材。
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from models import (
    LearnerConcept,
    LearnerStuckPoint,
    QuizAnswer,
    QuizAttempt,
    TeachingPreference,
)

EXPLANATION_STYLES = (
    "examples_first",
    "intuition_then_formula",
    "formula_first",
)
VERBOSITY_LEVELS = ("short", "normal", "detailed")
CONCEPT_STATUSES = ("not_covered", "covered", "needs_review")
STUCK_STATUSES = ("open", "resolved")

PROMPT_CONCEPT_LIMIT = 20
PROMPT_STUCK_LIMIT = 8
PROMPT_NOTE_CHARS = 200
PROMPT_SUMMARY_CHARS = 160
PROMPT_WRONG_QUESTION_LIMIT = 8


class LearningPersistError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class LearningValidationError(ValueError):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _commit(db: AsyncSession, *, code: str, message: str) -> None:
    try:
        await db.flush()
        await db.commit()
    except Exception as exc:
        await db.rollback()
        raise LearningPersistError(code, message) from exc


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


async def submit_quiz(
    db: AsyncSession,
    *,
    user_id: str,
    item_id: str,
    quiz_id: str,
    answers: list[dict],
    concepts: list[dict],
) -> QuizAttempt:
    question_ids = [row["question_id"] for row in answers]
    if len(question_ids) != len(set(question_ids)):
        raise LearningValidationError("同一次答卷里 question_id 不能重复")
    if not answers:
        raise LearningValidationError("答卷至少包含一道题")

    now = _now()
    attempt = QuizAttempt(
        attempt_id=str(uuid4()),
        user_id=user_id,
        item_id=item_id,
        quiz_id=quiz_id,
        score=sum(1 for row in answers if row["is_correct"]),
        submitted_at=now,
        created_at=now,
        updated_at=now,
    )
    attempt.answers = [
        QuizAnswer(
            question_id=row["question_id"],
            user_id=user_id,
            answer=row["answer"],
            is_correct=row["is_correct"],
            created_at=now,
            updated_at=now,
        )
        for row in answers
    ]
    db.add(attempt)
    await apply_concepts(
        db,
        user_id=user_id,
        concepts=concepts,
        inherited_item_id=item_id,
    )
    await _commit(
        db,
        code="quiz_not_persisted",
        message="测验提交没有保存成功，请重试。本次不应显示为已提交。",
    )
    return attempt


async def list_quiz_attempts(
    db: AsyncSession,
    *,
    user_id: str,
    item_id: str,
    quiz_id: str | None = None,
) -> list[QuizAttempt]:
    stmt = (
        select(QuizAttempt)
        .where(
            QuizAttempt.user_id == user_id,
            QuizAttempt.item_id == item_id,
        )
        .options(selectinload(QuizAttempt.answers))
        .order_by(QuizAttempt.submitted_at.desc(), QuizAttempt.attempt_id.desc())
        .limit(50)
    )
    if quiz_id:
        stmt = stmt.where(QuizAttempt.quiz_id == quiz_id)
    return list((await db.scalars(stmt)).all())


async def get_quiz_attempt(
    db: AsyncSession,
    *,
    user_id: str,
    attempt_id: str,
) -> QuizAttempt | None:
    return await db.scalar(
        select(QuizAttempt)
        .where(
            QuizAttempt.attempt_id == attempt_id,
            QuizAttempt.user_id == user_id,
        )
        .options(selectinload(QuizAttempt.answers))
    )


async def apply_concepts(
    db: AsyncSession,
    *,
    user_id: str,
    concepts: list[dict],
    inherited_item_id: str | None,
) -> list[LearnerConcept]:
    seen: set[str] = set()
    kept: list[LearnerConcept] = []
    for row in concepts:
        concept_id = row["concept_id"]
        if concept_id in seen:
            raise LearningValidationError("同一次请求里 concept_id 不能重复")
        seen.add(concept_id)
        item_id = row.get("item_id")
        if item_id is None and inherited_item_id is not None:
            item_id = inherited_item_id
        existing = await db.get(LearnerConcept, (user_id, concept_id))
        if row["status"] == "not_covered":
            if existing is not None:
                await db.delete(existing)
            continue
        now = _now()
        if existing is None:
            existing = LearnerConcept(
                user_id=user_id,
                concept_id=concept_id,
                item_id=item_id,
                status=row["status"],
                created_at=now,
                updated_at=now,
            )
            db.add(existing)
        else:
            existing.item_id = _kept_item_id(existing.item_id, item_id)
            existing.status = row["status"]
            existing.updated_at = now
        kept.append(existing)
    return kept


async def save_concepts(
    db: AsyncSession,
    *,
    user_id: str,
    concepts: list[dict],
) -> list[LearnerConcept]:
    kept = await apply_concepts(
        db,
        user_id=user_id,
        concepts=concepts,
        inherited_item_id=None,
    )
    await _commit(
        db,
        code="concept_not_persisted",
        message="知识点没有保存成功，请重试。",
    )
    return kept


async def list_concepts(
    db: AsyncSession,
    *,
    user_id: str,
    item_id: str | None,
) -> list[LearnerConcept]:
    stmt = select(LearnerConcept).where(LearnerConcept.user_id == user_id)
    if item_id is not None:
        stmt = stmt.where(LearnerConcept.item_id == item_id)
    rows = list((await db.scalars(stmt)).all())
    rows.sort(key=lambda row: (row.status != "needs_review", row.concept_id))
    return rows


async def create_stuck_point(
    db: AsyncSession,
    *,
    user_id: str,
    summary: str,
    item_id: str | None,
    concept_id: str | None,
) -> LearnerStuckPoint:
    now = _now()
    row = LearnerStuckPoint(
        stuck_id=str(uuid4()),
        user_id=user_id,
        summary=summary.strip(),
        status="open",
        item_id=item_id,
        concept_id=concept_id,
        resolved_at=None,
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    await _commit(
        db,
        code="stuck_point_not_persisted",
        message="卡点没有保存成功，请重试。",
    )
    return row


async def update_stuck_point(
    db: AsyncSession,
    *,
    user_id: str,
    stuck_id: str,
    status: str,
    summary: str | None,
) -> LearnerStuckPoint | None:
    row = await db.get(LearnerStuckPoint, stuck_id)
    if row is None or row.user_id != user_id:
        return None
    now = _now()
    row.status = status
    if summary is not None:
        row.summary = summary.strip()
    if status == "resolved":
        if row.resolved_at is None:
            row.resolved_at = now
    else:
        row.resolved_at = None
    row.updated_at = now
    await _commit(
        db,
        code="stuck_point_not_persisted",
        message="卡点没有保存成功，请重试。",
    )
    return row


async def list_stuck_points(
    db: AsyncSession,
    *,
    user_id: str,
    item_id: str | None,
    status: str | None,
) -> list[LearnerStuckPoint]:
    stmt = select(LearnerStuckPoint).where(LearnerStuckPoint.user_id == user_id)
    if item_id is not None:
        stmt = stmt.where(LearnerStuckPoint.item_id == item_id)
    if status is not None:
        stmt = stmt.where(LearnerStuckPoint.status == status)
    stmt = stmt.order_by(LearnerStuckPoint.updated_at.desc())
    return list((await db.scalars(stmt)).all())


async def get_preference(
    db: AsyncSession,
    *,
    user_id: str,
) -> TeachingPreference | None:
    return await db.get(TeachingPreference, user_id)


async def save_preference(
    db: AsyncSession,
    *,
    user_id: str,
    explanation_style: str,
    verbosity: str,
    note: str | None,
) -> TeachingPreference:
    if explanation_style not in EXPLANATION_STYLES:
        raise LearningValidationError("explanation_style 无效")
    if verbosity not in VERBOSITY_LEVELS:
        raise LearningValidationError("verbosity 无效")
    cleaned_note = note.strip() if note else None
    if cleaned_note == "":
        cleaned_note = None
    now = _now()
    row = await db.get(TeachingPreference, user_id)
    if row is None:
        row = TeachingPreference(
            user_id=user_id,
            explanation_style=explanation_style,
            verbosity=verbosity,
            note=cleaned_note,
            created_at=now,
            updated_at=now,
        )
        db.add(row)
    else:
        row.explanation_style = explanation_style
        row.verbosity = verbosity
        row.note = cleaned_note
        row.updated_at = now
    await _commit(
        db,
        code="preference_not_persisted",
        message="讲解偏好没有保存成功，请重试。",
    )
    return row


async def lesson_summary(
    db: AsyncSession,
    *,
    user_id: str,
    item_id: str,
) -> dict:
    attempt_count = int(
        await db.scalar(
            select(func.count())
            .select_from(QuizAttempt)
            .where(
                QuizAttempt.user_id == user_id,
                QuizAttempt.item_id == item_id,
            )
        )
        or 0
    )
    latest = await db.scalar(
        select(QuizAttempt)
        .where(
            QuizAttempt.user_id == user_id,
            QuizAttempt.item_id == item_id,
        )
        .options(selectinload(QuizAttempt.answers))
        .order_by(QuizAttempt.submitted_at.desc(), QuizAttempt.attempt_id.desc())
        .limit(1)
    )
    concepts = await list_concepts(db, user_id=user_id, item_id=item_id)
    visible = concepts[:20]
    return {
        "item_id": item_id,
        "quizzed": attempt_count > 0,
        "attempt_count": attempt_count,
        "latest_score": None if latest is None else latest.score,
        "latest_question_count": None
        if latest is None
        else len(list(latest.answers)),
        "latest_quiz_id": None if latest is None else latest.quiz_id,
        "latest_submitted_at": None if latest is None else latest.submitted_at,
        "covered_count": sum(1 for row in concepts if row.status == "covered"),
        "needs_review_count": sum(
            1 for row in concepts if row.status == "needs_review"
        ),
        "concepts": [
            {
                "concept_id": row.concept_id,
                "status": row.status,
                "updated_at": row.updated_at,
            }
            for row in visible
        ],
    }


def _kept_item_id(current: str | None, incoming: str | None) -> str | None:
    """已有课时不改归属。concept_id 跨课稳定，不能被另一课的写入挪走。"""
    if current is None:
        return incoming
    return current


def _status_label(status: str) -> str:
    if status == "needs_review":
        return "需复习"
    if status == "covered":
        return "已覆盖"
    return status


async def build_layer2_prompt(
    db: AsyncSession,
    *,
    user_id: str,
    item_id: str | None,
    has_history: bool,
) -> str:
    """组装第二层。只引用已保存记录，不抄入作答全文。

    当前课优先，但不丢掉其他课。是否已有记录按该用户的全部记录判断。
    """
    preference = await get_preference(db, user_id=user_id)
    concepts = list(
        (
            await db.scalars(
                select(LearnerConcept).where(LearnerConcept.user_id == user_id)
            )
        ).all()
    )
    concepts.sort(key=lambda row: _concept_prompt_key(row, item_id))

    stuck_stmt = select(LearnerStuckPoint).where(
        LearnerStuckPoint.user_id == user_id,
        LearnerStuckPoint.status == "open",
    )
    stuck_points = list((await db.scalars(stuck_stmt)).all())
    if item_id:
        stuck_points.sort(
            key=lambda row: (row.item_id != item_id, row.concept_id or "", row.stuck_id)
        )

    latest_any = await _latest_attempt(db, user_id=user_id, item_id=None)
    latest_item = (
        await _latest_attempt(db, user_id=user_id, item_id=item_id)
        if item_id
        else None
    )
    latest_other = (
        await _latest_attempt(db, user_id=user_id, exclude_item_id=item_id)
        if item_id
        else None
    )

    lines = ["[第二层 学习状态]", "以下内容来自已保存的学习记录，不属于教材正文。"]
    has_records = any((preference, concepts, stuck_points, latest_any))
    if has_records:
        lines.append(
            "请按这些记录继续教学，不要把该学习者当成第一次上课的新学员。"
        )
    else:
        lines.append("当前没有已保存的测验、知识点、卡点或讲解偏好。")

    if preference is not None:
        lines.append(
            "讲解偏好："
            f"explanation_style={preference.explanation_style}；"
            f"verbosity={preference.verbosity}"
        )
        if preference.note:
            lines.append("偏好备注：" + _clip(preference.note, PROMPT_NOTE_CHARS))

    if concepts:
        lines.append("知识点：")
        for row in concepts[:PROMPT_CONCEPT_LIMIT]:
            item_label = row.item_id or "跨课"
            lines.append(
                f"- {row.concept_id}：{_status_label(row.status)}（item_id={item_label}）"
            )
        if len(concepts) > PROMPT_CONCEPT_LIMIT:
            lines.append("其余知识点已省略。")

    if stuck_points:
        lines.append("卡住的点：")
        for row in stuck_points[:PROMPT_STUCK_LIMIT]:
            parts = [_clip(row.summary, PROMPT_SUMMARY_CHARS)]
            if row.item_id:
                parts.append(f"item_id={row.item_id}")
            if row.concept_id:
                parts.append(f"concept_id={row.concept_id}")
            lines.append("- " + "；".join(parts))
        if len(stuck_points) > PROMPT_STUCK_LIMIT:
            lines.append("其余未解决卡点已省略。")

    if latest_item is not None:
        lines.append(_quiz_line("本课近期测验", latest_item))
    if latest_other is not None:
        lines.append(_quiz_line("其他课最近测验", latest_other))
    if item_id is None and latest_any is not None:
        lines.append(_quiz_line("近期测验", latest_any))

    if has_history:
        lines.append("本会话已有对话历史，只作补充，不替代以上学习记录。")
    return "\n".join(lines)


def _concept_prompt_key(row: LearnerConcept, item_id: str | None) -> tuple:
    if item_id and row.item_id == item_id:
        group = 0
    elif row.item_id is None:
        group = 1
    else:
        group = 2
    review_rank = 0 if row.status == "needs_review" else 1
    return (group, review_rank, row.concept_id)


async def _latest_attempt(
    db: AsyncSession,
    *,
    user_id: str,
    item_id: str | None = None,
    exclude_item_id: str | None = None,
) -> QuizAttempt | None:
    stmt = (
        select(QuizAttempt)
        .where(QuizAttempt.user_id == user_id)
        .options(selectinload(QuizAttempt.answers))
        .order_by(QuizAttempt.submitted_at.desc(), QuizAttempt.attempt_id.desc())
        .limit(1)
    )
    if item_id:
        stmt = stmt.where(QuizAttempt.item_id == item_id)
    if exclude_item_id:
        stmt = stmt.where(QuizAttempt.item_id != exclude_item_id)
    return await db.scalar(stmt)


def _quiz_line(prefix: str, attempt: QuizAttempt) -> str:
    wrong = [
        answer.question_id
        for answer in attempt.answers
        if not answer.is_correct
    ][:PROMPT_WRONG_QUESTION_LIMIT]
    wrong_label = "、".join(wrong) if wrong else "无"
    return (
        f"{prefix}："
        f"item_id={attempt.item_id} "
        f"quiz_id={attempt.quiz_id} "
        f"score={attempt.score}/{len(list(attempt.answers))} "
        f"submitted_at={attempt.submitted_at.isoformat()} "
        f"错题={wrong_label}"
    )
