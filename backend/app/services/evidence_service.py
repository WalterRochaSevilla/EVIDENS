"""Lógica de negocio para evidencias por docente, carpetas ordenadas, observaciones y descargas."""

import hashlib
import json
import re
import zipfile
from pathlib import Path
from typing import Any

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.evidence_package import EvidencePackage
from app.repositories import evidence_repository, token_repository
from app.schemas.evidence import (
    EvidenceItemResponse,
    ObservationItem,
    SessionEvidenceGroupResponse,
)
from app.services import monitor_state, session_service, storage_service, token_service
from app.services.ws_manager import ws_manager


def _slug(texto: str) -> str:
    limpio = re.sub(r"[^A-Za-z0-9_\- ]", "", (texto or "").strip())
    return re.sub(r"\s+", "_", limpio)[:70] or "sin_nombre"


def _calcular_conteos(keylog: dict[str, Any]) -> tuple[int, int, int]:
    dispositivos = keylog.get("dispositivos")
    dev_map = dispositivos if isinstance(dispositivos, dict) else {}
    total_cmds = sum(len(v) for v in dev_map.values() if isinstance(v, list))
    cronologia = keylog.get("cronologia")
    alertas = (
        [e for e in cronologia if isinstance(e, dict) and e.get("tipo") == "alerta"]
        if isinstance(cronologia, list)
        else []
    )
    return len(dev_map), total_cmds, len(alertas)


def _tiene_video_en_evidencia(keylog: dict[str, Any], clips: list[dict[str, Any]]) -> bool:
    video = keylog.get("video")
    if isinstance(video, dict) and bool(video.get("archivo")):
        return True
    return len(clips) > 0


def _evidencia_a_schema(ev: EvidencePackage) -> EvidenceItemResponse:
    tok = ev.token_ref
    session = tok.session if tok else None
    cfg = (session.config if session else None) or {}
    keylog = ev.keylog if isinstance(ev.keylog, dict) else {}
    meta = keylog.get("metadata") if isinstance(keylog.get("metadata"), dict) else {}
    devs, cmds, alerts = _calcular_conteos(keylog)
    clips = ev.clips if isinstance(ev.clips, list) else []
    has_zip = bool(ev.pkt_file_path)
    has_pkt = bool(keylog.get("archivos_pkt")) and has_zip
    obs = token_service.leer_observaciones_estacion(cfg, ev.token_id)
    motivo_anul = token_service.leer_motivo_anulacion(cfg, ev.token_id) or str(
        meta.get("motivo_anulacion", "")
    ).strip()
    estado = str(meta.get("estado_sesion", "FINALIZADO"))
    if motivo_anul and "ANULAD" not in estado.upper():
        estado = "ANULADO_POR_DOCENTE"
    return EvidenceItemResponse(
        id=ev.id,
        token_id=ev.token_id,
        session_id=session.id if session else 0,
        session_name=str(cfg.get("name", f"Sesión #{session.id if session else 0}")),
        student_name=tok.student.name if (tok and tok.student) else "Estudiante",
        vlsm_group=tok.vlsm_group if tok else "",
        station_mac=tok.station_mac if tok else None,
        uploaded_at=ev.uploaded_at,
        estado_sesion=estado,
        sha256=ev.sha256,
        total_commands=cmds,
        total_alerts=alerts,
        devices_count=devs,
        has_zip=has_zip,
        has_pkt=has_pkt,
        has_video=_tiene_video_en_evidencia(keylog, clips) and has_zip,
        annulment_reason=motivo_anul,
        observations=obs,
        keylog=keylog,
        clips=clips,
    )


def generar_txt_comandos(
    keylog: dict[str, Any],
    student_name: str,
    observations: list[ObservationItem] | None = None,
    annulment_reason: str = "",
) -> str:
    """Genera comandos_por_dispositivo.txt al vuelo desde PostgreSQL con notas del docente."""
    meta = keylog.get("metadata") if isinstance(keylog.get("metadata"), dict) else {}
    dispositivos = keylog.get("dispositivos") if isinstance(keylog.get("dispositivos"), dict) else {}
    estado = str(meta.get("estado_sesion", "FINALIZADO"))
    motivo = annulment_reason.strip() or str(meta.get("motivo_anulacion", "")).strip()
    lineas = [
        f"EVIDENS — Comandos por Dispositivo ({student_name})",
        f"Fecha entrega: {meta.get('fecha_entrega', 'N/A')} | Estado: {estado}",
    ]
    if motivo:
        lineas.append(f"Motivo de anulación: {motivo}")
    lineas.append("=" * 64)
    if observations:
        lineas.append("\n[OBSERVACIONES DEL DOCENTE]")
        for item in observations:
            autor = f" ({item.docente})" if item.docente else ""
            lineas.append(f"  [{item.hora or '--:--:--'}]{autor}: {item.texto}")
    if not dispositivos:
        lineas.append("\n(Sin comandos CLI registrados en Cisco Packet Tracer)")
        return "\n".join(lineas) + "\n"
    for equipo, cmds in dispositivos.items():
        lista = cmds if isinstance(cmds, list) else []
        lineas.append(f"\n[{equipo}] ({len(lista)} comandos)")
        lineas.extend(f"  {c}" for c in lista)
    return "\n".join(lineas) + "\n"


def extraer_desde_zip_a_cache(zip_path: Path, cache_dir: Path, kind: str) -> Path | None:
    if not zip_path.exists() or not zipfile.is_zipfile(zip_path):
        return None
    cache_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        candidatos = _buscar_miembro_zip(zf.namelist(), kind)
        if not candidatos:
            return None
        miembro = candidatos[0]
        nombre_salida = "resumen_incidentes.mp4" if kind == "video" else Path(miembro).name
        destino = cache_dir / nombre_salida
        destino.write_bytes(zf.read(miembro))
        return destino


def _buscar_miembro_zip(nombres: list[str], kind: str) -> list[str]:
    if kind == "video":
        return [n for n in nombres if Path(n).name.lower() == "resumen_incidentes.mp4"]
    if kind == "pkt":
        return [n for n in nombres if n.lower().endswith(".pkt")]
    return []


async def _cargar_evidencia_de_docente(
    db: AsyncSession, evidence_id: int, teacher_id: int
) -> EvidencePackage:
    ev = await evidence_repository.get_by_id(db, evidence_id)
    if ev is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidencia no encontrada.")
    session = ev.token_ref.session if ev.token_ref else None
    session_service.require_session_owner(session, teacher_id)
    return ev


async def upload_evidence_package(
    db: AsyncSession,
    station_token: str,
    desarrollo_json: str,
    zip_file: UploadFile | None,
    _pkt_file: UploadFile | None = None,
) -> EvidenceItemResponse:
    """Guarda el .zip ordenado en <tipo_examen>/<slug_sesion>/<estudiante>/ sin duplicación."""
    tok = await token_repository.get_token_by_code(db, station_token)
    if tok is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token de estación no encontrado.")
    try:
        keylog = json.loads(desarrollo_json)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="JSON de evidencia inválido.") from exc

    session_cfg = (tok.session.config if tok.session else None) or {}
    session_name = str(session_cfg.get("name", f"sesion_{tok.session_id}"))
    student_name = tok.student.name if tok.student else f"estudiante_{tok.student_id}"
    carpeta_tipo = storage_service.carpeta_tipo_examen(tok.session.type if tok.session else "")
    clave_zip = ""
    if zip_file is not None:
        clave_zip = (
            f"{carpeta_tipo}/{_slug(session_name)}/{_slug(student_name)}/"
            f"entrega_{_slug(student_name)}.zip"
        )
        storage_service.put_bytes(clave_zip, await zip_file.read(), content_type="application/zip")

    integridad = keylog.get("integridad") if isinstance(keylog.get("integridad"), dict) else {}
    sha256 = str(integridad.get("sha256_json") or hashlib.sha256(desarrollo_json.encode("utf-8")).hexdigest())[:64]
    video = keylog.get("video") if isinstance(keylog.get("video"), dict) else {}
    clips = video.get("capitulos", []) if isinstance(video.get("capitulos"), list) else []

    guardada = await evidence_repository.upsert_evidence(
        db, token_id=tok.id, keylog=keylog, pkt_file_path=clave_zip, clips=clips, sha256=sha256
    )
    meta = keylog.get("metadata") if isinstance(keylog.get("metadata"), dict) else {}
    monitor_state.mark_station_closed(tok.token, str(meta.get("estado_sesion", "FINALIZADO")))
    await ws_manager.broadcast_to_teachers(
        tok.session_id, {"type": "evidence_uploaded", "token_id": tok.id}
    )
    completa = await evidence_repository.get_by_id(db, guardada.id)
    return _evidencia_a_schema(completa or guardada)


async def list_grouped_evidences(
    db: AsyncSession, teacher_id: int
) -> list[SessionEvidenceGroupResponse]:
    evidences = await evidence_repository.list_all_with_context(db)
    grupos: dict[int, SessionEvidenceGroupResponse] = {}
    for ev in evidences:
        session = ev.token_ref.session if ev.token_ref else None
        if not session_service.session_belongs_to_teacher(session, teacher_id):
            continue
        item = _evidencia_a_schema(ev)
        sid = item.session_id
        if sid not in grupos:
            grupos[sid] = SessionEvidenceGroupResponse(
                session_id=sid,
                session_name=item.session_name,
                exam_type=session.type if session else "parcial",
                is_active=bool(session and session.ended_at is None),
                started_at=session.started_at if session else None,
                ended_at=session.ended_at if session else None,
                evidences=[],
            )
        grupos[sid].evidences.append(item)
    return list(grupos.values())


async def resolve_text_download(
    db: AsyncSession, evidence_id: int, kind: str, teacher_id: int
) -> tuple[bytes, str, str]:
    """Genera json o txt al vuelo incluyendo observaciones del docente y motivo de anulación."""
    ev = await _cargar_evidencia_de_docente(db, evidence_id, teacher_id)
    student = ev.token_ref.student.name if (ev.token_ref and ev.token_ref.student) else f"evidencia_{ev.id}"
    slug = _slug(student)
    cfg = (ev.token_ref.session.config if (ev.token_ref and ev.token_ref.session) else None) or {}
    observations = token_service.leer_observaciones_estacion(cfg, ev.token_id)
    motivo_anul = token_service.leer_motivo_anulacion(cfg, ev.token_id)
    keylog = dict(ev.keylog) if isinstance(ev.keylog, dict) else {}

    if kind == "json":
        if observations:
            keylog["observaciones_docente"] = [o.model_dump() for o in observations]
        if motivo_anul:
            meta = dict(keylog.get("metadata") or {})
            meta["motivo_anulacion"] = motivo_anul
            keylog["metadata"] = meta
        contenido = json.dumps(keylog, indent=2, ensure_ascii=False).encode("utf-8")
        return contenido, f"desarrollo_{slug}.json", "application/json"

    txt = generar_txt_comandos(keylog, student, observations, motivo_anul).encode("utf-8")
    return txt, f"comandos_{slug}.txt", "text/plain; charset=utf-8"


def _buscar_en_cache(cache_dir: Path, kind: str) -> Path | None:
    if kind == "video":
        candidato = cache_dir / "resumen_incidentes.mp4"
        return candidato if candidato.exists() else None
    pkts = list(cache_dir.glob("*.pkt"))
    return pkts[0] if pkts else None


async def resolve_binary_download(
    db: AsyncSession, evidence_id: int, kind: str, teacher_id: int
) -> tuple[Path, str]:
    """Sirve zip, pkt o video usando caché temporal y verificando pertenencia al docente."""
    ev = await _cargar_evidencia_de_docente(db, evidence_id, teacher_id)
    if not ev.pkt_file_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidencia sin paquete .zip.")
    cache_dir = storage_service.get_evidence_cache_dir(ev.id)
    if kind in ("pkt", "video"):
        en_cache = _buscar_en_cache(cache_dir, kind)
        if en_cache is not None:
            return en_cache, ("video/mp4" if kind == "video" else "application/octet-stream")

    zip_path = storage_service.ensure_local_file(ev.pkt_file_path, cache_dir / Path(ev.pkt_file_path).name)
    if zip_path is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Archivo .zip no disponible.")
    if kind == "zip":
        return zip_path, "application/zip"

    extraido = extraer_desde_zip_a_cache(zip_path, cache_dir, kind)
    if extraido is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Archivo {kind} no presente en el .zip.")
    return extraido, ("video/mp4" if kind == "video" else "application/octet-stream")
