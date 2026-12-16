"""Capa unificada de almacenamiento binario sin duplicación (disco local o Cloudflare R2 S3)."""

import tempfile
from pathlib import Path
from typing import Any

from app.core.config import settings

_LOCAL_STORAGE_ROOT = Path(__file__).resolve().parents[2] / "storage"
_CACHE_ROOT = Path(tempfile.gettempdir()) / "evidens_cache"


def _es_r2() -> bool:
    return settings.storage_backend.strip().lower() == "r2"


def carpeta_tipo_examen(exam_type: str) -> str:
    """Mapea el tipo de sesión a su carpeta raíz ordenada en almacenamiento local / R2."""
    tipo = (exam_type or "").strip().lower()
    if tipo.startswith("parcial"):
        return "parciales"
    if tipo.startswith("recuperatorio"):
        return "recuperatorios"
    if tipo.startswith("final"):
        return "finales"
    return "otros"


def _normalizar_clave(key: str) -> str:
    return key.replace("\\", "/").lstrip("/")


def _ruta_local(key: str) -> Path:
    candidato = Path(key)
    if candidato.is_absolute():
        return candidato
    return _LOCAL_STORAGE_ROOT / _normalizar_clave(key)


def _crear_cliente_r2() -> Any:
    import boto3

    return boto3.client(
        "s3",
        endpoint_url=settings.r2_endpoint_url,
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key,
        region_name="auto",
    )


def get_evidence_cache_dir(evidence_id: int) -> Path:
    carpeta = _CACHE_ROOT / str(evidence_id)
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def get_session_cache_dir(session_id: int) -> Path:
    carpeta = _CACHE_ROOT / f"session_{session_id}"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def put_bytes(key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
    clave = _normalizar_clave(key)
    if _es_r2():
        cliente = _crear_cliente_r2()
        cliente.put_object(
            Bucket=settings.r2_bucket_name,
            Key=clave,
            Body=data,
            ContentType=content_type,
        )
        return clave
    destino = _LOCAL_STORAGE_ROOT / clave
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(data)
    return clave


def exists(key: str) -> bool:
    if not key:
        return False
    if _es_r2() and not Path(key).is_absolute():
        try:
            _crear_cliente_r2().head_object(
                Bucket=settings.r2_bucket_name, Key=_normalizar_clave(key)
            )
            return True
        except Exception:
            return False
    ruta = _ruta_local(key)
    return ruta.exists() and ruta.is_file()


def ensure_local_file(key: str, cache_path: Path) -> Path | None:
    """Devuelve una ruta local legible; en modo R2 descarga una vez a la caché temporal."""
    if not key:
        return None
    if not _es_r2() or Path(key).is_absolute():
        ruta = _ruta_local(key)
        return ruta if ruta.exists() and ruta.is_file() else None

    if cache_path.exists() and cache_path.is_file():
        return cache_path
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        resp = _crear_cliente_r2().get_object(
            Bucket=settings.r2_bucket_name, Key=_normalizar_clave(key)
        )
        cache_path.write_bytes(resp["Body"].read())
        return cache_path
    except Exception:
        return None
