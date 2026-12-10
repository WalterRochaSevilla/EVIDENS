"""Modelo SQLAlchemy de la tabla exam_tokens (asignación de estación y grupo VLSM)."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ExamToken(Base):
    __tablename__ = "exam_tokens"
    __table_args__ = (
        UniqueConstraint("session_id", "student_id", name="uq_exam_tokens_session_student"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("exam_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token: Mapped[str] = mapped_column(String(10), nullable=False, unique=True, index=True)
    station_mac: Mapped[str | None] = mapped_column(String(17), nullable=True)
    vlsm_group: Mapped[str] = mapped_column(String(20), nullable=False)
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    enabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    session = relationship("ExamSession", back_populates="tokens")
    student = relationship("User", back_populates="tokens")
    evidence = relationship(
        "EvidencePackage", back_populates="token_ref", uselist=False, cascade="all, delete-orphan"
    )
