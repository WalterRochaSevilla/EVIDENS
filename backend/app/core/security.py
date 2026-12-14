"""Utilidades criptográficas: hash bcrypt directo (Python 3.12+) y tokens JWT HS256."""

from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
from fastapi import HTTPException, status
from jose import JWTError, jwt

from app.core.config import settings

_JWT_ALGORITHM = "HS256"


def hash_password(plain_password: str) -> str:
    """Genera un hash bcrypt seguro usando la librería bcrypt directamente."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Compara una contraseña en texto plano contra su hash bcrypt almacenado."""
    if not plain_password or not hashed_password:
        return False
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(subject: str, extra_claims: dict[str, Any] | None = None) -> str:
    """Emite un JWT firmado con HS256 y expiración configurable por JWT_EXPIRE_MINUTES."""
    ahora = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "iat": int(ahora.timestamp()),
        "exp": ahora + timedelta(minutes=settings.jwt_expire_minutes),
    }
    if extra_claims:
        payload.update(extra_claims)
    return str(jwt.encode(payload, settings.effective_jwt_secret, algorithm=_JWT_ALGORITHM))


def decode_access_token(token: str) -> dict[str, Any]:
    """Decodifica y valida la firma/expiración del JWT o lanza HTTP 401."""
    try:
        return dict(jwt.decode(token, settings.effective_jwt_secret, algorithms=[_JWT_ALGORITHM]))
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesión inválida o expirada. Inicie sesión nuevamente.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
