"""Modelo SQLAlchemy de la tabla evidence_packages (evidencia consolidada 1:1 por token)."""

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class EvidencePackage(Base):
    __tablename__ = "evidence_packages"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    token_id: Mapped[int] = mapped_column(
        ForeignKey("exam_tokens.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    keylog: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    pkt_file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    clips: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)

    token_ref = relationship("ExamToken", back_populates="evidence")
