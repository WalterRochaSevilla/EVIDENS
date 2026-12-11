"""Repositorio async para persistencia y consulta de paquetes en evidence_packages."""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.evidence_package import EvidencePackage
from app.models.exam_token import ExamToken


async def get_by_token_id(db: AsyncSession, token_id: int) -> EvidencePackage | None:
    stmt = select(EvidencePackage).where(EvidencePackage.token_id == token_id)
    return (await db.execute(stmt)).scalar_one_or_none()


async def get_by_id(db: AsyncSession, evidence_id: int) -> EvidencePackage | None:
    stmt = (
        select(EvidencePackage)
        .options(selectinload(EvidencePackage.token_ref).selectinload(ExamToken.student))
        .options(selectinload(EvidencePackage.token_ref).selectinload(ExamToken.session))
        .where(EvidencePackage.id == evidence_id)
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def upsert_evidence(
    db: AsyncSession,
    token_id: int,
    keylog: dict[str, Any],
    pkt_file_path: str,
    clips: list[dict[str, Any]],
    sha256: str,
) -> EvidencePackage:
    existing = await get_by_token_id(db, token_id)
    ahora = datetime.now(timezone.utc)
    if existing is not None:
        existing.uploaded_at = ahora
        existing.keylog = keylog
        existing.pkt_file_path = pkt_file_path
        existing.clips = clips
        existing.sha256 = sha256
        await db.commit()
        await db.refresh(existing)
        return existing

    nuevo = EvidencePackage(
        token_id=token_id,
        uploaded_at=ahora,
        keylog=keylog,
        pkt_file_path=pkt_file_path,
        clips=clips,
        sha256=sha256,
    )
    db.add(nuevo)
    await db.commit()
    await db.refresh(nuevo)
    return nuevo


async def list_all_with_context(db: AsyncSession) -> list[EvidencePackage]:
    stmt = (
        select(EvidencePackage)
        .options(selectinload(EvidencePackage.token_ref).selectinload(ExamToken.student))
        .options(selectinload(EvidencePackage.token_ref).selectinload(ExamToken.session))
        .order_by(EvidencePackage.uploaded_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())
