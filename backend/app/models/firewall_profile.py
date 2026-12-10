"""Modelo SQLAlchemy de la tabla firewall_profiles (dominios bloqueados por perfil)."""

from sqlalchemy import String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class FirewallProfile(Base):
    __tablename__ = "firewall_profiles"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    blocked_domains: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)

    sessions = relationship("ExamSession", back_populates="firewall_profile")
