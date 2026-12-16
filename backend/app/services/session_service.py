"""Lógica de negocio del ciclo de vida de sesiones de examen (aisladas por docente)."""

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.exam_session import ExamSession
from app.models.user import User
from app.repositories import session_repository, token_repository
from app.schemas.session import (
    ExamSessionCreate,
    ExamSessionResponse,
    VlsmGroupSchema,
)
from app.services import monitor_state
from app.services.ws_manager import ws_manager


def session_belongs_to_teacher(session: ExamSession | None, teacher_id: int) -> bool:
    """Retorna True solo si la sesión fue creada por teacher_id (sesiones legacy sin dueño quedan ocultas)."""
    if session is None:
        return False
    cfg = session.config or {}
    owner_id = cfg.get("teacher_id")
    if owner_id is None:
        return False
    try:
        return int(owner_id) == int(teacher_id)
    except (TypeError, ValueError):
        return False


def require_session_owner(session: ExamSession | None, teacher_id: int) -> ExamSession:
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sesión no encontrada.")
    if not session_belongs_to_teacher(session, teacher_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tiene permisos para acceder a esta sesión.",
        )
    return session


def calcular_segundos_restantes(session: ExamSession) -> int:
    if session.ended_at is not None or session.started_at is None:
        return 0
    cfg = session.config or {}
    duracion = int(cfg.get("duration_minutes", 90))
    fin = session.started_at + timedelta(minutes=duracion)
    return max(0, int((fin - datetime.now(timezone.utc)).total_seconds()))


def _session_a_schema(session: ExamSession) -> ExamSessionResponse:
    cfg = session.config or {}
    grupos = [VlsmGroupSchema(**g) for g in cfg.get("vlsm_groups", [])]
    topo = cfg.get("topology_file_name")
    return ExamSessionResponse(
        id=session.id,
        name=str(cfg.get("name", f"Sesión #{session.id}")),
        type=session.type,
        general_token=str(cfg.get("general_token", "")),
        duration_minutes=int(cfg.get("duration_minutes", 90)),
        remaining_seconds=calcular_segundos_restantes(session),
        started_at=session.started_at,
        ended_at=session.ended_at,
        vlsm_groups=grupos,
        instructions_file_name=cfg.get("instructions_file_name"),
        topology_file_name=topo,
        uses_default_topology=(topo is None),
        blocked_domains=list(cfg.get("blocked_domains", [])),
        monitored_keywords=list(cfg.get("monitored_keywords", [])),
    )


async def create_session(
    db: AsyncSession, payload: ExamSessionCreate, teacher: User
) -> ExamSessionResponse:
    activas = await session_repository.list_active_sessions(db)
    if any(session_belongs_to_teacher(s, teacher.id) for s in activas):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya tiene una sesión de examen activa. Finalícela antes de crear otra.",
        )
    token_limpio = payload.general_token.strip().upper()
    if any(str((s.config or {}).get("general_token", "")).strip().upper() == token_limpio for s in activas):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El código general ya está en uso por otra sesión activa. Genere otro código.",
        )

    config_data: dict[str, Any] = {
        "teacher_id": teacher.id,
        "teacher_email": teacher.email,
        "name": payload.name.strip(),
        "general_token": token_limpio,
        "duration_minutes": payload.duration_minutes,
        "vlsm_groups": [g.model_dump() for g in payload.vlsm_groups],
        "instructions_file_name": payload.instructions_file_name,
        "topology_file_name": payload.topology_file_name,
        "blocked_domains": payload.blocked_domains,
        "monitored_keywords": payload.monitored_keywords,
        "station_observations": {},
        "station_annulments": {},
    }
    nueva = ExamSession(
        type=payload.type,
        started_at=datetime.now(timezone.utc),
        ended_at=None,
        config=config_data,
    )
    guardada = await session_repository.create_session(db, nueva)
    return _session_a_schema(guardada)


async def get_active_session(db: AsyncSession, teacher_id: int) -> ExamSessionResponse | None:
    activas = await session_repository.list_active_sessions(db)
    propia = next((s for s in activas if session_belongs_to_teacher(s, teacher_id)), None)
    return _session_a_schema(propia) if propia else None


async def finish_session(
    db: AsyncSession, session_id: int, teacher_id: int
) -> ExamSessionResponse:
    session = require_session_owner(await session_repository.get_session_by_id(db, session_id), teacher_id)
    session.ended_at = datetime.now(timezone.utc)
    guardada = await session_repository.save_session(db, session)
    return _session_a_schema(guardada)


async def list_finished_sessions(db: AsyncSession, teacher_id: int) -> list[ExamSessionResponse]:
    sesiones = await session_repository.list_finished_sessions(db)
    return [_session_a_schema(s) for s in sesiones if session_belongs_to_teacher(s, teacher_id)]


async def adjust_session_time(
    db: AsyncSession, session_id: int, delta_minutes: int, teacher_id: int
) -> ExamSessionResponse:
    session = require_session_owner(await session_repository.get_session_by_id(db, session_id), teacher_id)
    cfg = dict(session.config or {})
    nueva_duracion = max(10, min(300, int(cfg.get("duration_minutes", 90)) + delta_minutes))
    cfg["duration_minutes"] = nueva_duracion
    session.config = cfg
    guardada = await session_repository.save_session(db, session)
    tokens = await token_repository.list_tokens_by_session(db, session_id)
    monitor_state.queue_time_delta([t.token for t in tokens], delta_minutes * 60)
    restantes = calcular_segundos_restantes(guardada)
    for tok in tokens:
        await ws_manager.push_to_station(
            tok.token, {"type": "control", "remaining_seconds": restantes}
        )
    await ws_manager.broadcast_to_teachers(
        session_id, {"type": "session_updated", "remaining_seconds": restantes}
    )
    return _session_a_schema(guardada)
