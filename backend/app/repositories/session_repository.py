"""Repositorio async para acceso a datos de exam_sessions."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.exam_session import ExamSession


async def list_active_sessions(db: AsyncSession) -> list[ExamSession]:
    """Devuelve todas las sesiones actualmente en curso (ended_at IS NULL)."""
    stmt = (
        select(ExamSession)
        .where(ExamSession.ended_at.is_(None))
        .order_by(ExamSession.id.desc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_active_session(db: AsyncSession) -> ExamSession | None:
    """Devuelve la sesión más reciente actualmente en curso (ended_at IS NULL), si existe."""
    activas = await list_active_sessions(db)
    return activas[0] if activas else None


async def get_session_by_id(db: AsyncSession, session_id: int) -> ExamSession | None:
    stmt = select(ExamSession).where(ExamSession.id == session_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def list_finished_sessions(db: AsyncSession) -> list[ExamSession]:
    stmt = (
        select(ExamSession)
        .where(ExamSession.ended_at.is_not(None))
        .order_by(ExamSession.ended_at.desc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_session(db: AsyncSession, session_obj: ExamSession) -> ExamSession:
    db.add(session_obj)
    await db.commit()
    await db.refresh(session_obj)
    return session_obj


async def save_session(db: AsyncSession, session_obj: ExamSession) -> ExamSession:
    await db.commit()
    await db.refresh(session_obj)
    return session_obj
