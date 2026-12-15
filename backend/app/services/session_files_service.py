"""Almacenamiento y entrega segura de archivos reales de sesión (.pdf/.docx/.doc y .pkt)."""

import re
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories import session_repository
from app.services import storage_service

_ALLOWED_INSTRUCTIONS_EXT = {".pdf", ".docx", ".doc"}
_ALLOWED_TOPOLOGY_EXT = {".pkt"}
_MEDIA_TYPES: dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".doc": "application/msword",
    ".pkt": "application/octet-stream",
}


def _sanitizar_nombre_archivo(nombre: str, fallback: str) -> str:
    base = Path(nombre or fallback).name.strip()
    limpio = re.sub(r"[^A-Za-z0-9._\- áéíóúÁÉÍÓÚñÑ()]", "", base)
    return limpio or fallback


def _validar_extension(filename: str, permitidas: set[str], etiqueta: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in permitidas:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Formato no permitido para {etiqueta}. Use: {', '.join(sorted(permitidas))}.",
        )
    return ext


async def save_session_files(
    db: AsyncSession,
    session_id: int,
    instructions_file: UploadFile | None,
    topology_file: UploadFile | None,
) -> dict[str, str | None]:
    session = await session_repository.get_session_by_id(db, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sesión no encontrada.")

    cfg = dict(session.config or {})

    if instructions_file is not None and instructions_file.filename:
        nombre = _sanitizar_nombre_archivo(instructions_file.filename, "instrucciones.pdf")
        _validar_extension(nombre, _ALLOWED_INSTRUCTIONS_EXT, "instrucciones")
        clave = f"sessions/{session_id}/instructions__{nombre}"
        storage_service.put_bytes(clave, await instructions_file.read())
        cfg["instructions_file_name"] = nombre
        cfg["instructions_storage_name"] = clave

    if topology_file is not None and topology_file.filename:
        nombre = _sanitizar_nombre_archivo(topology_file.filename, "topologia.pkt")
        _validar_extension(nombre, _ALLOWED_TOPOLOGY_EXT, "topología")
        clave = f"sessions/{session_id}/topology__{nombre}"
        storage_service.put_bytes(clave, await topology_file.read())
        cfg["topology_file_name"] = nombre
        cfg["topology_storage_name"] = clave

    session.config = cfg
    await session_repository.save_session(db, session)
    return {
        "instructions_file_name": cfg.get("instructions_file_name"),
        "topology_file_name": cfg.get("topology_file_name"),
    }


async def resolve_session_file(db: AsyncSession, session_id: int, kind: str) -> tuple[Path, str, str]:
    if kind not in ("instructions", "topology"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tipo de archivo inválido.")
    session = await session_repository.get_session_by_id(db, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sesión no encontrada.")

    cfg = session.config or {}
    storage_ref = str(cfg.get(f"{kind}_storage_name") or "")
    display_name = str(cfg.get(f"{kind}_file_name") or Path(storage_ref).name)
    if not storage_ref:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Archivo no adjuntado en la sesión.")

    clave = storage_ref if "/" in storage_ref else f"sessions/{session_id}/{storage_ref}"
    cache_dest = storage_service.get_session_cache_dir(session_id) / Path(clave).name
    ruta = storage_service.ensure_local_file(clave, cache_dest)
    if ruta is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Archivo no encontrado en almacenamiento.")
    media_type = _MEDIA_TYPES.get(Path(display_name).suffix.lower(), "application/octet-stream")
    return ruta, display_name, media_type
