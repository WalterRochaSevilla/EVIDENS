"""Lógica de negocio del ciclo de vida de sesiones de examen (una sesión activa a la vez)."""

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.exam_session import ExamSession
from app.repositories import session_repository, token_repository
from app.schemas.session import (
    ExamSessionCreate,
    ExamSessionResponse,
    VlsmGroupSchema,
)
from app.services import monitor_state
from app.services.ws_manager import ws_manager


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


async def create_session(db: AsyncSession, payload: ExamSessionCreate) -> ExamSessionResponse:
    activa = await session_repository.get_active_session(db)
    if activa is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una sesión de examen activa. Finalícela antes de crear otra.",
        )

    config_data: dict[str, Any] = {
        "name": payload.name.strip(),
        "general_token": payload.general_token.strip().upper(),
        "duration_minutes": payload.duration_minutes,
        "vlsm_groups": [g.model_dump() for g in payload.vlsm_groups],
        "instructions_file_name": payload.instructions_file_name,
        "topology_file_name": payload.topology_file_name,
        "blocked_domains": payload.blocked_domains,
        "monitored_keywords": payload.monitored_keywords,
    }
    nueva = ExamSession(
        type=payload.type,
        started_at=datetime.now(timezone.utc),
        ended_at=None,
        config=config_data,
    )
    guardada = await session_repository.create_session(db, nueva)
    return _session_a_schema(guardada)


async def get_active_session(db: AsyncSession) -> ExamSessionResponse | None:
    activa = await session_repository.get_active_session(db)
    return _session_a_schema(activa) if activa else None


async def finish_session(db: AsyncSession, session_id: int) -> ExamSessionResponse:
    session = await session_repository.get_session_by_id(db, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sesión no encontrada.")
    session.ended_at = datetime.now(timezone.utc)
    guardada = await session_repository.save_session(db, session)
    return _session_a_schema(guardada)


async def list_finished_sessions(db: AsyncSession) -> list[ExamSessionResponse]:
    sesiones = await session_repository.list_finished_sessions(db)
    return [_session_a_schema(s) for s in sesiones]


async def adjust_session_time(
    db: AsyncSession, session_id: int, delta_minutes: int
) -> ExamSessionResponse:
    session = await session_repository.get_session_by_id(db, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sesión no encontrada.")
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
