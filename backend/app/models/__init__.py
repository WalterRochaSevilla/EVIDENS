"""Registro central de los 5 modelos SQLAlchemy para autogeneración en Alembic."""

from app.models.evidence_package import EvidencePackage
from app.models.exam_session import ExamSession
from app.models.exam_token import ExamToken
from app.models.firewall_profile import FirewallProfile
from app.models.user import User

__all__ = [
    "User",
    "FirewallProfile",
    "ExamSession",
    "ExamToken",
    "EvidencePackage",
]
