"""Lógica de autenticación docente JWT + dependencias FastAPI para proteger rutas."""

from fastapi import Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import create_access_token, decode_access_token, verify_password
from app.models.user import User
from app.repositories import user_repository
from app.schemas.auth import LoginRequest, LoginResponse, TeacherInfoResponse

_UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Autenticación requerida para acceder a este recurso.",
    headers={"WWW-Authenticate": "Bearer"},
)


def _user_a_schema(user: User) -> TeacherInfoResponse:
    return TeacherInfoResponse(id=user.id, name=user.name, email=user.email, role=user.role)


def _extraer_bearer(authorization: str | None) -> str:
    if not authorization:
        return ""
    partes = authorization.strip().split(" ", 1)
    if len(partes) == 2 and partes[0].lower() == "bearer":
        return partes[1].strip()
    return ""


async def authenticate_teacher(db: AsyncSession, payload: LoginRequest) -> LoginResponse:
    """Valida credenciales de un docente (role == 'teacher') contra PostgreSQL y emite JWT."""
    user = await user_repository.get_by_email(db, payload.email)
    if user is None or user.role != "teacher" or not user.hashed_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo o contraseña incorrectos.",
        )
    if not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo o contraseña incorrectos.",
        )
    token = create_access_token(
        subject=str(user.id),
        extra_claims={"email": user.email, "role": user.role},
    )
    return LoginResponse(access_token=token, user=_user_a_schema(user))


async def resolve_teacher_from_token(db: AsyncSession, raw_token: str) -> User:
    if not raw_token:
        raise _UNAUTHORIZED
    claims = decode_access_token(raw_token)
    try:
        user_id = int(str(claims.get("sub", "0")))
    except ValueError as exc:
        raise _UNAUTHORIZED from exc
    user = await user_repository.get_by_id(db, user_id)
    if user is None or user.role != "teacher":
        raise _UNAUTHORIZED
    return user


async def get_current_teacher(
    authorization: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Dependencia estricta por cabecera Authorization: Bearer <jwt>."""
    return await resolve_teacher_from_token(db, _extraer_bearer(authorization))


async def get_current_teacher_flexible(
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Acepta JWT por Bearer o query ?token=... (descargas directas y <video src>)."""
    raw = _extraer_bearer(authorization) or (token or "").strip()
    return await resolve_teacher_from_token(db, raw)
