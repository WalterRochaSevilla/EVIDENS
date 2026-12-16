"""Schemas Pydantic v2 para alertas en vivo, ajuste de tiempo y paquetes de evidencia."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class StationAlertItem(BaseModel):
    hora: str = ""
    motivo: str = Field(..., min_length=1, max_length=120)
    ventana: str = ""
    proceso: str = ""
    clip: str = ""
    detalle: str = ""


class ObservationItem(BaseModel):
    hora: str = ""
    texto: str = Field(..., min_length=1, max_length=500)
    docente: str = ""


class ObservationCreateRequest(BaseModel):
    texto: str = Field(..., min_length=1, max_length=500)


class AnnulStationRequest(BaseModel):
    motivo: str = Field(default="", max_length=300)


class TimeAdjustRequest(BaseModel):
    delta_minutes: int = Field(..., ge=-120, le=120)


class EvidenceItemResponse(BaseModel):
    id: int
    token_id: int
    session_id: int
    session_name: str
    student_name: str
    vlsm_group: str
    station_mac: str | None
    uploaded_at: datetime
    estado_sesion: str
    sha256: str
    total_commands: int
    total_alerts: int
    devices_count: int
    has_zip: bool
    has_pkt: bool
    has_video: bool = False
    annulment_reason: str = ""
    observations: list[ObservationItem] = Field(default_factory=list)
    keylog: dict[str, Any]
    clips: list[dict[str, Any]]


class SessionEvidenceGroupResponse(BaseModel):
    session_id: int
    session_name: str
    exam_type: str = "parcial"
    is_active: bool
    started_at: datetime | None
    ended_at: datetime | None
    evidences: list[EvidenceItemResponse]
