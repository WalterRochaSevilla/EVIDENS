"""Almacenamiento y entrega segura de archivos reales de sesión (.docx/.pdf y .pkt)."""

import re
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories import session_repository

_SESSIONS_STORAGE_ROOT = Path(__file__).resolve().parents[2] / "storage" / "sessions"
_ALLOWED_INSTRUCTIONS_EXT = {".pdf", ".docx", ".doc", ".txt"}
_ALLOWED_TOPOLOGY_EXT = {".pkt"}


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


def _directorio_sesion(session_id: int) -> Path:
    carpeta = _SESSIONS_STORAGE_ROOT / str(session_id)
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


async def save_session_files(
    db: AsyncSession,
    session_id: int,
    instructions_file: UploadFile | None,
    topology_file: UploadFile | None,
) -> dict[str, str | None]:
    session = await session_repository.get_session_by_id(db, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sesión no encontrada.")

    carpeta = _directorio_sesion(session_id)
    cfg = dict(session.config or {})

    if instructions_file is not None and instructions_file.filename:
        nombre = _sanitizar_nombre_archivo(instructions_file.filename, "instrucciones.pdf")
        _validar_extension(nombre, _ALLOWED_INSTRUCTIONS_EXT, "instrucciones")
        (carpeta / f"instructions__{nombre}").write_bytes(await instructions_file.read())
        cfg["instructions_file_name"] = nombre
        cfg["instructions_storage_name"] = f"instructions__{nombre}"

    if topology_file is not None and topology_file.filename:
        nombre = _sanitizar_nombre_archivo(topology_file.filename, "topologia.pkt")
        _validar_extension(nombre, _ALLOWED_TOPOLOGY_EXT, "topología")
        (carpeta / f"topology__{nombre}").write_bytes(await topology_file.read())
        cfg["topology_file_name"] = nombre
        cfg["topology_storage_name"] = f"topology__{nombre}"

    session.config = cfg
    await session_repository.save_session(db, session)
    return {
        "instructions_file_name": cfg.get("instructions_file_name"),
        "topology_file_name": cfg.get("topology_file_name"),
    }


async def resolve_session_file(db: AsyncSession, session_id: int, kind: str) -> tuple[Path, str]:
    if kind not in ("instructions", "topology"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tipo de archivo inválido.")
    session = await session_repository.get_session_by_id(db, session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sesión no encontrada.")

    cfg = session.config or {}
    storage_name = cfg.get(f"{kind}_storage_name")
    display_name = cfg.get(f"{kind}_file_name") or storage_name
    if not storage_name:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Archivo no adjuntado en la sesión.")

    ruta = _SESSIONS_STORAGE_ROOT / str(session_id) / str(storage_name)
    if not ruta.exists() or not ruta.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Archivo no encontrado en almacenamiento.")
    return ruta, str(display_name)
