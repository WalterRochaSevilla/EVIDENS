"""Repositorio async para acceso a datos de users (estudiantes) y exam_tokens."""

import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.exam_token import ExamToken
from app.models.user import User


def _slug_email_estudiante(name: str) -> str:
    limpio = re.sub(r"[^a-z0-9]+", ".", name.strip().lower()).strip(".") or "estudiante"
    return f"{limpio[:90]}@estudiante.evidens.local"


async def get_or_create_student(db: AsyncSession, student_name: str) -> User:
    email = _slug_email_estudiante(student_name)
    stmt = select(User).where(User.email == email)
    existing = (await db.execute(stmt)).scalar_one_or_none()
    if existing:
        return existing

    student = User(name=student_name.strip(), email=email, hashed_password=None, role="student")
    db.add(student)
    await db.commit()
    await db.refresh(student)
    return student


async def get_token_by_session_and_student(
    db: AsyncSession, session_id: int, student_id: int
) -> ExamToken | None:
    stmt = select(ExamToken).where(
        ExamToken.session_id == session_id, ExamToken.student_id == student_id
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def get_token_by_code(db: AsyncSession, station_token: str) -> ExamToken | None:
    stmt = (
        select(ExamToken)
        .options(
            selectinload(ExamToken.session),
            selectinload(ExamToken.student),
            selectinload(ExamToken.evidence),
        )
        .where(ExamToken.token == station_token)
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def get_token_by_id(db: AsyncSession, token_id: int) -> ExamToken | None:
    stmt = (
        select(ExamToken)
        .options(
            selectinload(ExamToken.student),
            selectinload(ExamToken.evidence),
            selectinload(ExamToken.session),
        )
        .where(ExamToken.id == token_id)
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def list_tokens_by_session(db: AsyncSession, session_id: int) -> list[ExamToken]:
    stmt = (
        select(ExamToken)
        .options(
            selectinload(ExamToken.student),
            selectinload(ExamToken.evidence),
            selectinload(ExamToken.session),
        )
        .where(ExamToken.session_id == session_id)
        .order_by(ExamToken.validated_at.asc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def create_token(db: AsyncSession, token_obj: ExamToken) -> ExamToken:
    db.add(token_obj)
    await db.commit()
    await db.refresh(token_obj)
    return token_obj


async def save_token(db: AsyncSession, token_obj: ExamToken) -> ExamToken:
    await db.commit()
    await db.refresh(token_obj)
    return token_obj
