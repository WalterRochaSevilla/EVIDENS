"""Modelo SQLAlchemy de la tabla exam_sessions (sesiones de examen de Redes I)."""

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ExamSession(Base):
    __tablename__ = "exam_sessions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    firewall_profile_id: Mapped[int | None] = mapped_column(
        ForeignKey("firewall_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    type: Mapped[str] = mapped_column(String(30), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    config: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    firewall_profile = relationship("FirewallProfile", back_populates="sessions")
    tokens = relationship("ExamToken", back_populates="session", cascade="all, delete-orphan")
