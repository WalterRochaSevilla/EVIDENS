"""Lógica de negocio de validación de token general, asignación VLSM, observaciones y control."""

import re
import secrets
import string
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.exam_session import ExamSession
from app.models.exam_token import ExamToken
from app.models.user import User
from app.repositories import session_repository, token_repository
from app.schemas.evidence import ObservationItem, StationAlertItem
from app.schemas.session import (
    StationControlResponse,
    StationSummaryResponse,
    TokenValidateRequest,
    TokenValidateResponse,
)
from app.services import monitor_state, session_service
from app.services.ws_manager import ws_manager

_ALFABETO_TOKEN = string.ascii_uppercase + string.digits
_MAPA_ACENTOS = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
_ERR_ESTACION_NO_ENCONTRADA = "Estación no encontrada."
_ERR_TOKEN_NO_REGISTRADO = "Token no registrado."


def _normalizar_texto(texto: str) -> str:
    return texto.translate(_MAPA_ACENTOS).strip().upper()


def _generar_token_estacion() -> str:
    return "".join(secrets.choice(_ALFABETO_TOKEN) for _ in range(10))


def _tokens_palabras(texto: str) -> set[str]:
    return set(re.findall(r"[A-Z0-9]+", _normalizar_texto(texto)))


def _buscar_grupo_sorteado(grupos: list[dict[str, Any]], nombre_norm: str) -> dict[str, Any] | None:
    palabras_est = _tokens_palabras(nombre_norm)
    mejor_grupo: dict[str, Any] | None = None
    mejor_puntaje = 0
    for grupo in grupos:
        for inscrito in grupo.get("students", []):
            palabras_ins = _tokens_palabras(str(inscrito))
            if palabras_ins and palabras_ins.issubset(palabras_est) and len(palabras_ins) > mejor_puntaje:
                mejor_puntaje = len(palabras_ins)
                mejor_grupo = grupo
    return mejor_grupo


def _seleccionar_grupo_vlsm(
    grupos: list[dict[str, Any]], student_name: str, existentes: list[ExamToken]
) -> dict[str, Any]:
    sorteado = _buscar_grupo_sorteado(grupos, _normalizar_texto(student_name))
    if sorteado is not None:
        return sorteado
    conteo = {g["name"]: 0 for g in grupos}
    for tok in existentes:
        if tok.vlsm_group in conteo:
            conteo[tok.vlsm_group] += 1
    elegido = min(conteo, key=lambda k: conteo[k])
    return next(g for g in grupos if g["name"] == elegido)


def leer_observaciones_estacion(cfg: dict[str, Any], token_id: int) -> list[ObservationItem]:
    mapa = cfg.get("station_observations")
    if not isinstance(mapa, dict):
        return []
    lista = mapa.get(str(token_id), [])
    if not isinstance(lista, list):
        return []
    return [ObservationItem(**item) for item in lista if isinstance(item, dict) and item.get("texto")]


def leer_motivo_anulacion(cfg: dict[str, Any], token_id: int, station_token: str = "") -> str:
    mapa = cfg.get("station_annulments")
    if isinstance(mapa, dict):
        val = str(mapa.get(str(token_id), "")).strip()
        if val:
            return val
    return monitor_state.get_annulment_reason(station_token) if station_token else ""


def _token_a_resumen(
    tok: ExamToken, session_cfg: dict[str, Any] | None = None
) -> StationSummaryResponse:
    nombre = tok.student.name if tok.student else f"Estudiante #{tok.student_id}"
    ev = tok.evidence
    if session_cfg is not None:
        cfg = session_cfg
    elif tok.session is not None and tok.session.config:
        cfg = tok.session.config
    else:
        cfg = {}
    alertas = [StationAlertItem(**a) for a in monitor_state.get_alerts(tok.token)]
    motivo_anul = leer_motivo_anulacion(cfg, tok.id, tok.token)
    estado = monitor_state.resolve_station_status(tok.token, tok.enabled_at is not None, ev is not None)
    if motivo_anul:
        estado = "annulled"
    return StationSummaryResponse(
        token_id=tok.id,
        station_token=tok.token,
        student_name=nombre,
        station_mac=tok.station_mac,
        vlsm_group=tok.vlsm_group,
        validated_at=tok.validated_at,
        enabled_at=tok.enabled_at,
        status=estado,
        is_online=monitor_state.is_station_online(tok.token, estado),
        alert_count=len(alertas),
        alerts=alertas,
        observations=leer_observaciones_estacion(cfg, tok.id),
        annulment_reason=motivo_anul,
        has_evidence=ev is not None,
        evidence_id=ev.id if ev is not None else None,
    )


def _resolver_sesion_por_token(
    activas: list[ExamSession], token_ingresado: str
) -> tuple[ExamSession, list[dict[str, Any]]]:
    if not activas:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No existe una sesión de examen activa en este momento.",
        )
    buscado = token_ingresado.strip().upper()
    coincidente = next(
        (s for s in activas if str((s.config or {}).get("general_token", "")).strip().upper() == buscado),
        None,
    )
    if coincidente is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El código de acceso no corresponde a ninguna sesión de examen activa.",
        )
    grupos = (coincidente.config or {}).get("vlsm_groups", [])
    if not grupos:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La sesión activa no tiene grupos VLSM configurados.",
        )
    return coincidente, grupos


async def _cargar_token_de_docente(
    db: AsyncSession, token_id: int, teacher_id: int
) -> ExamToken:
    tok = await token_repository.get_token_by_id(db, token_id)
    if tok is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_ERR_ESTACION_NO_ENCONTRADA)
    session_service.require_session_owner(tok.session, teacher_id)
    return tok


async def validate_student_token(
    db: AsyncSession, payload: TokenValidateRequest
) -> TokenValidateResponse:
    """Identifica inequívocamente la sesión activa mediante el código general (R1-XXXXXX)."""
    activas = await session_repository.list_active_sessions(db)
    activa, grupos = _resolver_sesion_por_token(activas, payload.token)
    cfg = activa.config or {}

    estudiante = await token_repository.get_or_create_student(db, payload.student_name)
    existente = await token_repository.get_token_by_session_and_student(db, activa.id, estudiante.id)
    if existente is not None:
        tok = existente
        if payload.station_mac and tok.station_mac != payload.station_mac:
            tok.station_mac = payload.station_mac
            await token_repository.save_token(db, tok)
        grupo_obj = next((g for g in grupos if g["name"] == tok.vlsm_group), grupos[0])
    else:
        tokens_sesion = await token_repository.list_tokens_by_session(db, activa.id)
        grupo_obj = _seleccionar_grupo_vlsm(grupos, estudiante.name, tokens_sesion)
        tok = await token_repository.create_token(
            db,
            ExamToken(
                session_id=activa.id,
                student_id=estudiante.id,
                token=_generar_token_estacion(),
                station_mac=payload.station_mac or None,
                vlsm_group=str(grupo_obj["name"]),
                validated_at=datetime.now(timezone.utc),
            ),
        )

    monitor_state.record_heartbeat(tok.token)
    await ws_manager.broadcast_to_teachers(
        activa.id, {"type": "station_joined", "station_token": tok.token}
    )
    return TokenValidateResponse(
        valid=True,
        session_id=activa.id,
        session_name=str(cfg.get("name", f"Sesión #{activa.id}")),
        student_name=estudiante.name,
        station_token=tok.token,
        vlsm_group=tok.vlsm_group,
        vlsm_content=str(grupo_obj.get("content", "")),
        duration_minutes=int(cfg.get("duration_minutes", 90)),
        remaining_seconds=session_service.calcular_segundos_restantes(activa),
        enabled=tok.enabled_at is not None,
        blocked_domains=list(cfg.get("blocked_domains", [])),
        monitored_keywords=list(cfg.get("monitored_keywords", [])),
        has_instructions_file=bool(cfg.get("instructions_storage_name")),
        has_topology_file=bool(cfg.get("topology_storage_name")),
        instructions_file_name=cfg.get("instructions_file_name"),
    )


async def list_session_stations(
    db: AsyncSession, session_id: int, teacher_id: int
) -> list[StationSummaryResponse]:
    session = session_service.require_session_owner(
        await session_repository.get_session_by_id(db, session_id), teacher_id
    )
    tokens = await token_repository.list_tokens_by_session(db, session_id)
    cfg = session.config or {}
    return [_token_a_resumen(t, cfg) for t in tokens]


async def enable_station(
    db: AsyncSession, token_id: int, teacher_id: int
) -> StationSummaryResponse:
    tok = await _cargar_token_de_docente(db, token_id, teacher_id)
    tok.enabled_at = datetime.now(timezone.utc)
    await token_repository.save_token(db, tok)
    restantes = session_service.calcular_segundos_restantes(tok.session) if tok.session else 5400
    await ws_manager.push_to_station(
        tok.token, {"type": "control", "habilitado": True, "remaining_seconds": restantes}
    )
    await ws_manager.broadcast_to_teachers(
        tok.session_id, {"type": "station_updated", "token_id": tok.id}
    )
    return _token_a_resumen(tok)


async def get_station_control(db: AsyncSession, station_token: str) -> StationControlResponse:
    tok = await token_repository.get_token_by_code(db, station_token)
    if tok is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_ERR_TOKEN_NO_REGISTRADO)
    monitor_state.record_heartbeat(tok.token)
    cfg = (tok.session.config if tok.session else None) or {}
    duracion_seg = int(cfg.get("duration_minutes", 90)) * 60
    restantes = session_service.calcular_segundos_restantes(tok.session) if tok.session else duracion_seg
    accion_local, delta_seg = monitor_state.consume_control_for_station(tok.token)
    motivo_anul = leer_motivo_anulacion(cfg, tok.id, tok.token)
    accion = accion_local or ("ANULADO_POR_DOCENTE" if motivo_anul else "")
    if not accion and tok.session and tok.session.ended_at:
        accion = "FINALIZADO_POR_DOCENTE"
    return StationControlResponse(
        habilitado=tok.enabled_at is not None,
        duracion_segundos=restantes,
        remaining_seconds=restantes,
        accion=accion,
        motivo_anulacion=motivo_anul,
        delta_segundos=delta_seg,
    )


async def register_station_alert(
    db: AsyncSession, station_token: str, alert: StationAlertItem
) -> dict[str, str]:
    tok = await token_repository.get_token_by_code(db, station_token)
    if tok is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_ERR_TOKEN_NO_REGISTRADO)
    alerta_dict = alert.model_dump()
    monitor_state.record_alert(tok.token, alerta_dict)
    await ws_manager.broadcast_to_teachers(
        tok.session_id, {"type": "alert", "station_token": tok.token, "alert": alerta_dict}
    )
    return {"status": "ok"}


async def send_station_action(
    db: AsyncSession, token_id: int, action: str, teacher_id: int, motivo: str = ""
) -> StationSummaryResponse:
    tok = await _cargar_token_de_docente(db, token_id, teacher_id)
    motivo_limpio = motivo.strip()
    if action == "ANULADO_POR_DOCENTE" and tok.session is not None:
        cfg = dict(tok.session.config or {})
        anulaciones = dict(cfg.get("station_annulments") or {})
        anulaciones[str(tok.id)] = motivo_limpio or "Anulado por el docente."
        cfg["station_annulments"] = anulaciones
        tok.session.config = cfg
        await session_repository.save_session(db, tok.session)
        motivo_limpio = anulaciones[str(tok.id)]

    monitor_state.queue_station_action(tok.token, action, motivo=motivo_limpio)
    orden_ws: dict[str, Any] = {"type": "control", "accion": action}
    if motivo_limpio:
        orden_ws["motivo_anulacion"] = motivo_limpio
    await ws_manager.push_to_station(tok.token, orden_ws)
    await ws_manager.broadcast_to_teachers(
        tok.session_id, {"type": "station_updated", "token_id": tok.id}
    )
    return _token_a_resumen(tok)


async def add_station_observation(
    db: AsyncSession, token_id: int, texto: str, teacher: User
) -> StationSummaryResponse:
    tok = await _cargar_token_de_docente(db, token_id, teacher.id)
    if tok.session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sesión no encontrada.")
    nota = {
        "hora": datetime.now(timezone.utc).astimezone().strftime("%H:%M:%S"),
        "texto": texto.strip(),
        "docente": teacher.name,
    }
    cfg = dict(tok.session.config or {})
    mapa_obs = dict(cfg.get("station_observations") or {})
    lista_actual = list(mapa_obs.get(str(tok.id), []))
    lista_actual.append(nota)
    mapa_obs[str(tok.id)] = lista_actual
    cfg["station_observations"] = mapa_obs
    tok.session.config = cfg
    await session_repository.save_session(db, tok.session)
    await ws_manager.broadcast_to_teachers(
        tok.session_id, {"type": "station_updated", "token_id": tok.id}
    )
    return _token_a_resumen(tok)


async def list_station_observations(
    db: AsyncSession, token_id: int, teacher_id: int
) -> list[ObservationItem]:
    tok = await _cargar_token_de_docente(db, token_id, teacher_id)
    cfg = (tok.session.config if tok.session else None) or {}
    return leer_observaciones_estacion(cfg, tok.id)


async def adjust_station_time(
    db: AsyncSession, token_id: int, delta_minutes: int, teacher_id: int
) -> StationSummaryResponse:
    tok = await _cargar_token_de_docente(db, token_id, teacher_id)
    monitor_state.queue_time_delta([tok.token], delta_minutes * 60)
    return _token_a_resumen(tok)
