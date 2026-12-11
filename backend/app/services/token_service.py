"""Lógica de negocio de validación de token general, asignación VLSM y control de estaciones."""

import re
import secrets
import string
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.exam_session import ExamSession
from app.models.exam_token import ExamToken
from app.repositories import session_repository, token_repository
from app.schemas.session import (
    StationControlResponse,
    StationSummaryResponse,
    TokenValidateRequest,
    TokenValidateResponse,
)

_ALFABETO_TOKEN = string.ascii_uppercase + string.digits
_MAPA_ACENTOS = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")


def _normalizar_texto(texto: str) -> str:
    return texto.translate(_MAPA_ACENTOS).strip().upper()


def _generar_token_estacion() -> str:
    return "".join(secrets.choice(_ALFABETO_TOKEN) for _ in range(10))


def _tokens_palabras(texto: str) -> set[str]:
    return set(re.findall(r"[A-Z0-9]+", _normalizar_texto(texto)))


def _buscar_grupo_sorteado(grupos: list[dict[str, Any]], nombre_norm: str) -> dict[str, Any] | None:
    """Empareja por coincidencia exacta de palabras y prioriza el nombre más específico (homónimos)."""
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
    """Asigna el grupo sorteado para el estudiante o el menos ocupado por balanceo."""
    sorteado = _buscar_grupo_sorteado(grupos, _normalizar_texto(student_name))
    if sorteado is not None:
        return sorteado

    conteo = {g["name"]: 0 for g in grupos}
    for tok in existentes:
        if tok.vlsm_group in conteo:
            conteo[tok.vlsm_group] += 1
    elegido = min(conteo, key=lambda k: conteo[k])
    return next(g for g in grupos if g["name"] == elegido)


def _token_a_resumen(tok: ExamToken) -> StationSummaryResponse:
    nombre = tok.student.name if tok.student else f"Estudiante #{tok.student_id}"
    return StationSummaryResponse(
        token_id=tok.id,
        station_token=tok.token,
        student_name=nombre,
        station_mac=tok.station_mac,
        vlsm_group=tok.vlsm_group,
        validated_at=tok.validated_at,
        enabled_at=tok.enabled_at,
    )


def _validar_acceso_sesion(activa: ExamSession | None, token_ingresado: str) -> tuple[ExamSession, list[dict[str, Any]]]:
    if activa is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No existe una sesión de examen activa en este momento.",
        )
    cfg = activa.config or {}
    esperado = str(cfg.get("general_token", "")).strip().upper()
    if token_ingresado.strip().upper() != esperado:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El código de acceso no corresponde a la sesión de examen activa.",
        )
    grupos = cfg.get("vlsm_groups", [])
    if not grupos:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La sesión activa no tiene grupos VLSM configurados.",
        )
    return activa, grupos


async def validate_student_token(
    db: AsyncSession, payload: TokenValidateRequest
) -> TokenValidateResponse:
    """Valida que exista una sesión activa y que el token ingresado corresponda a ella."""
    activa_raw = await session_repository.get_active_session(db)
    activa, grupos = _validar_acceso_sesion(activa_raw, payload.token)
    cfg = activa.config or {}

    estudiante = await token_repository.get_or_create_student(db, payload.student_name)
    existente = await token_repository.get_token_by_session_and_student(db, activa.id, estudiante.id)
    if existente is not None:
        tok = existente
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

    return TokenValidateResponse(
        valid=True,
        session_id=activa.id,
        session_name=str(cfg.get("name", f"Sesión #{activa.id}")),
        student_name=estudiante.name,
        station_token=tok.token,
        vlsm_group=tok.vlsm_group,
        vlsm_content=str(grupo_obj.get("content", "")),
        duration_minutes=int(cfg.get("duration_minutes", 90)),
        enabled=tok.enabled_at is not None,
        blocked_domains=list(cfg.get("blocked_domains", [])),
        monitored_keywords=list(cfg.get("monitored_keywords", [])),
    )


async def list_session_stations(db: AsyncSession, session_id: int) -> list[StationSummaryResponse]:
    tokens = await token_repository.list_tokens_by_session(db, session_id)
    return [_token_a_resumen(t) for t in tokens]


async def enable_station(db: AsyncSession, token_id: int) -> StationSummaryResponse:
    tok = await token_repository.get_token_by_id(db, token_id)
    if tok is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Estación no encontrada.")
    tok.enabled_at = datetime.now(timezone.utc)
    await token_repository.save_token(db, tok)
    return _token_a_resumen(tok)


async def get_station_control(db: AsyncSession, station_token: str) -> StationControlResponse:
    tok = await token_repository.get_token_by_code(db, station_token)
    if tok is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token no registrado.")
    cfg = (tok.session.config if tok.session else None) or {}
    duracion_seg = int(cfg.get("duration_minutes", 90)) * 60
    accion = "FINALIZADO_POR_DOCENTE" if (tok.session and tok.session.ended_at) else ""
    return StationControlResponse(
        habilitado=tok.enabled_at is not None,
        duracion_segundos=duracion_seg,
        accion=accion,
    )
