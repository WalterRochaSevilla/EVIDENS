"""Lógica de negocio para recepción Multipart, almacenamiento y consulta de evidencias."""

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.evidence_package import EvidencePackage
from app.repositories import evidence_repository, token_repository
from app.schemas.evidence import EvidenceItemResponse, SessionEvidenceGroupResponse
from app.services import monitor_state

_STORAGE_ROOT = Path(__file__).resolve().parents[2] / "storage"


def _slug(texto: str) -> str:
    limpio = re.sub(r"[^A-Za-z0-9_\- ]", "", (texto or "").strip())
    return re.sub(r"\s+", "_", limpio)[:70] or "sin_nombre"


def _calcular_conteos(keylog: dict[str, Any]) -> tuple[int, int, int]:
    dispositivos = keylog.get("dispositivos")
    dev_map = dispositivos if isinstance(dispositivos, dict) else {}
    total_cmds = sum(len(v) for v in dev_map.values() if isinstance(v, list))
    cronologia = keylog.get("cronologia")
    alertas = [e for e in cronologia if isinstance(e, dict) and e.get("tipo") == "alerta"] if isinstance(cronologia, list) else []
    return len(dev_map), total_cmds, len(alertas)


def _evidencia_a_schema(ev: EvidencePackage) -> EvidenceItemResponse:
    tok = ev.token_ref
    session = tok.session if tok else None
    cfg = (session.config if session else None) or {}
    keylog = ev.keylog if isinstance(ev.keylog, dict) else {}
    meta = keylog.get("metadata") if isinstance(keylog.get("metadata"), dict) else {}
    devs, cmds, alerts = _calcular_conteos(keylog)
    zip_path = Path(ev.pkt_file_path) if ev.pkt_file_path else None
    carpeta = zip_path.parent if zip_path and zip_path.exists() else None
    has_pkt = bool(carpeta and any(carpeta.glob("*.pkt")))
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
        has_zip=bool(zip_path and zip_path.exists()),
        has_pkt=has_pkt,
        keylog=keylog,
        clips=ev.clips if isinstance(ev.clips, list) else [],
    )


async def upload_evidence_package(
    db: AsyncSession,
    station_token: str,
    desarrollo_json: str,
    zip_file: UploadFile | None,
    pkt_file: UploadFile | None,
) -> EvidenceItemResponse:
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
    destino = _STORAGE_ROOT / _slug(session_name) / _slug(student_name)
    destino.mkdir(parents=True, exist_ok=True)

    (destino / "desarrollo_examen.json").write_text(
        json.dumps(keylog, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    ruta_zip = destino / f"entrega_{_slug(student_name)}.zip"
    if zip_file is not None:
        ruta_zip.write_bytes(await zip_file.read())
    if pkt_file is not None and pkt_file.filename:
        (destino / f"{_slug(student_name)}.pkt").write_bytes(await pkt_file.read())

    integridad = keylog.get("integridad") if isinstance(keylog.get("integridad"), dict) else {}
    sha256 = str(integridad.get("sha256_json") or hashlib.sha256(desarrollo_json.encode("utf-8")).hexdigest())[:64]
    video = keylog.get("video") if isinstance(keylog.get("video"), dict) else {}
    clips = video.get("capitulos", []) if isinstance(video.get("capitulos"), list) else []

    guardada = await evidence_repository.upsert_evidence(
        db,
        token_id=tok.id,
        keylog=keylog,
        pkt_file_path=str(ruta_zip),
        clips=clips,
        sha256=sha256,
    )
    meta = keylog.get("metadata") if isinstance(keylog.get("metadata"), dict) else {}
    monitor_state.mark_station_closed(tok.token, str(meta.get("estado_sesion", "FINALIZADO")))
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


async def resolve_download_file(db: AsyncSession, evidence_id: int, kind: str) -> Path:
    ev = await evidence_repository.get_by_id(db, evidence_id)
    if ev is None or not ev.pkt_file_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidencia no encontrada.")
    ruta_zip = Path(ev.pkt_file_path)
    if kind == "zip" and ruta_zip.exists():
        return ruta_zip
    if kind == "pkt" and ruta_zip.parent.exists():
        pkts = list(ruta_zip.parent.glob("*.pkt"))
        if pkts:
            return pkts[0]
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Archivo .{kind} no disponible.")
