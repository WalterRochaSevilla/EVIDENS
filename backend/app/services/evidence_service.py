"""Lógica de negocio para recepción Multipart sin duplicación, caché temporal y descargas."""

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
from app.schemas.evidence import EvidenceItemResponse, SessionEvidenceGroupResponse
from app.services import monitor_state, storage_service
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
    return EvidenceItemResponse(
        id=ev.id,
        token_id=ev.token_id,
        session_id=session.id if session else 0,
        session_name=str(cfg.get("name", f"Sesión #{session.id if session else 0}")),
        student_name=tok.student.name if (tok and tok.student) else "Estudiante",
        vlsm_group=tok.vlsm_group if tok else "",
        station_mac=tok.station_mac if tok else None,
        uploaded_at=ev.uploaded_at,
        estado_sesion=str(meta.get("estado_sesion", "FINALIZADO")),
        sha256=ev.sha256,
        total_commands=cmds,
        total_alerts=alerts,
        devices_count=devs,
        has_zip=has_zip,
        has_pkt=has_pkt,
        has_video=_tiene_video_en_evidencia(keylog, clips) and has_zip,
        keylog=keylog,
        clips=clips,
    )


def generar_txt_comandos(keylog: dict[str, Any], student_name: str) -> str:
    """Genera comandos_por_dispositivo.txt al vuelo desde keylog.dispositivos en PostgreSQL."""
    meta = keylog.get("metadata") if isinstance(keylog.get("metadata"), dict) else {}
    dispositivos = keylog.get("dispositivos") if isinstance(keylog.get("dispositivos"), dict) else {}
    lineas = [
        f"EVIDENS — Comandos por Dispositivo ({student_name})",
        f"Fecha entrega: {meta.get('fecha_entrega', 'N/A')} | Estado: {meta.get('estado_sesion', 'FINALIZADO')}",
        "=" * 64,
    ]
    if not dispositivos:
        lineas.append("(Sin comandos CLI registrados en Cisco Packet Tracer)")
        return "\n".join(lineas) + "\n"
    for equipo, cmds in dispositivos.items():
        lista = cmds if isinstance(cmds, list) else []
        lineas.append(f"\n[{equipo}] ({len(lista)} comandos)")
        lineas.extend(f"  {c}" for c in lista)
    return "\n".join(lineas) + "\n"


def extraer_desde_zip_a_cache(zip_path: Path, cache_dir: Path, kind: str) -> Path | None:
    """Extrae resumen_incidentes.mp4 o el primer .pkt desde el .zip hacia la caché temporal."""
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


async def upload_evidence_package(
    db: AsyncSession,
    station_token: str,
    desarrollo_json: str,
    zip_file: UploadFile | None,
    _pkt_file: UploadFile | None = None,
) -> EvidenceItemResponse:
    """Guarda únicamente el .zip en almacenamiento (cero duplicación) y registra metadata en Neon."""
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
    clave_zip = ""
    if zip_file is not None:
        clave_zip = f"evidences/{_slug(session_name)}/{_slug(student_name)}/entrega_{_slug(student_name)}.zip"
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


async def list_grouped_evidences(db: AsyncSession) -> list[SessionEvidenceGroupResponse]:
    evidences = await evidence_repository.list_all_with_context(db)
    grupos: dict[int, SessionEvidenceGroupResponse] = {}
    for ev in evidences:
        item = _evidencia_a_schema(ev)
        session = ev.token_ref.session if ev.token_ref else None
        sid = item.session_id
        if sid not in grupos:
            grupos[sid] = SessionEvidenceGroupResponse(
                session_id=sid,
                session_name=item.session_name,
                is_active=bool(session and session.ended_at is None),
                started_at=session.started_at if session else None,
                ended_at=session.ended_at if session else None,
                evidences=[],
            )
        grupos[sid].evidences.append(item)
    return list(grupos.values())


async def resolve_text_download(
    db: AsyncSession, evidence_id: int, kind: str
) -> tuple[bytes, str, str]:
    """Genera json o txt al vuelo desde PostgreSQL sin leer almacenamiento binario."""
    ev = await evidence_repository.get_by_id(db, evidence_id)
    if ev is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidencia no encontrada.")
    student = ev.token_ref.student.name if (ev.token_ref and ev.token_ref.student) else f"evidencia_{ev.id}"
    slug = _slug(student)
    keylog = ev.keylog if isinstance(ev.keylog, dict) else {}
    if kind == "json":
        contenido = json.dumps(keylog, indent=2, ensure_ascii=False).encode("utf-8")
        return contenido, f"desarrollo_{slug}.json", "application/json"
    txt = generar_txt_comandos(keylog, student).encode("utf-8")
    return txt, f"comandos_{slug}.txt", "text/plain; charset=utf-8"


def _buscar_en_cache(cache_dir: Path, kind: str) -> Path | None:
    if kind == "video":
        candidato = cache_dir / "resumen_incidentes.mp4"
        return candidato if candidato.exists() else None
    pkts = list(cache_dir.glob("*.pkt"))
    return pkts[0] if pkts else None


async def resolve_binary_download(
    db: AsyncSession, evidence_id: int, kind: str
) -> tuple[Path, str]:
    """Sirve zip, pkt o video usando caché temporal sin duplicar archivos en R2."""
    ev = await evidence_repository.get_by_id(db, evidence_id)
    if ev is None or not ev.pkt_file_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidencia no encontrada.")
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
