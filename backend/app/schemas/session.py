"""Schemas Pydantic v2 para sesiones de examen, grupos VLSM y validación de tokens."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.evidence import ObservationItem, StationAlertItem

ExamTypeLiteral = Literal["parcial", "parcial_1", "parcial_2", "recuperatorio", "final"]


class VlsmGroupSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=40)
    content: str = Field(..., min_length=1)
    students: list[str] = Field(default_factory=list)


class ExamSessionCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=150)
    type: ExamTypeLiteral
    general_token: str = Field(..., min_length=3, max_length=16)
    duration_minutes: int = Field(default=90, ge=10, le=240)
    vlsm_groups: list[VlsmGroupSchema] = Field(..., min_length=1)
    instructions_file_name: str | None = None
    topology_file_name: str | None = None
    blocked_domains: list[str] = Field(default_factory=list)
    monitored_keywords: list[str] = Field(default_factory=list)


class ExamSessionResponse(BaseModel):
    id: int
    name: str
    type: str
    general_token: str
    duration_minutes: int
    remaining_seconds: int = 0
    started_at: datetime | None
    ended_at: datetime | None
    vlsm_groups: list[VlsmGroupSchema]
    instructions_file_name: str | None
    topology_file_name: str | None
    uses_default_topology: bool
    blocked_domains: list[str] = Field(default_factory=list)
    monitored_keywords: list[str] = Field(default_factory=list)


class TokenValidateRequest(BaseModel):
    token: str = Field(..., min_length=1, max_length=20)
    student_name: str = Field(..., min_length=2, max_length=150)
    station_mac: str = Field(default="", max_length=17)


class TokenValidateResponse(BaseModel):
    valid: bool
    session_id: int
    session_name: str
    student_name: str
    station_token: str
    vlsm_group: str
    vlsm_content: str
    duration_minutes: int
    remaining_seconds: int = 0
    enabled: bool
    blocked_domains: list[str] = Field(default_factory=list)
    monitored_keywords: list[str] = Field(default_factory=list)
    has_instructions_file: bool = False
    has_topology_file: bool = False
    instructions_file_name: str | None = None


class StationSummaryResponse(BaseModel):
    token_id: int
    station_token: str
    student_name: str
    station_mac: str | None
    vlsm_group: str
    validated_at: datetime | None
    enabled_at: datetime | None
    status: str = "waiting_vlsm"
    is_online: bool = True
    alert_count: int = 0
    alerts: list[StationAlertItem] = Field(default_factory=list)
    observations: list[ObservationItem] = Field(default_factory=list)
    annulment_reason: str = ""
    has_evidence: bool = False
    evidence_id: int | None = None


class StationControlResponse(BaseModel):
    habilitado: bool
    duracion_segundos: int
    remaining_seconds: int = 0
    accion: str = ""
    motivo_anulacion: str = ""
    delta_segundos: int = 0
